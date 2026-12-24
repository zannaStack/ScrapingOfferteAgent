import os
import json
import logging
import re
import sys
import time
from datetime import datetime, date, timedelta
import requests
from bs4 import BeautifulSoup


def redact_telegram_token(value, token):
    """Rimuove il token Telegram da un testo prima di registrarlo o inviarlo."""
    text = str(value)
    if token:
        return text.replace(str(token), "[REDACTED]")
    return text


class TelegramTokenRedactionFilter(logging.Filter):
    def __init__(self):
        super().__init__()
        self.token = None

    def filter(self, record):
        if self.token:
            record.msg = redact_telegram_token(record.getMessage(), self.token)
            record.args = ()
            if record.exc_info:
                record.exc_text = redact_telegram_token(
                    logging.Formatter().formatException(record.exc_info),
                    self.token,
                )
                record.exc_info = None
            elif record.exc_text:
                record.exc_text = redact_telegram_token(record.exc_text, self.token)
        return True


telegram_token_redaction_filter = TelegramTokenRedactionFilter()

# Configura lo standard output/error per supportare caratteri unicode (es. emoji) su Windows console
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

# Configurazione del Logging in italiano
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("agent.log", encoding="utf-8")
    ]
)

for handler in logging.getLogger().handlers:
    handler.addFilter(telegram_token_redaction_filter)

# File per memorizzare le notifiche già inviate ed evitare duplicati
NOTIFICATIONS_FILE = "sent_notifications.json"


def set_telegram_token_for_redaction(token):
    telegram_token_redaction_filter.token = token


def load_config():
    """Carica la configurazione dal file config.json"""
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        logging.error("File config.json non trovato! Assicurarsi che sia nella stessa directory dello script.")
        raise
    except json.JSONDecodeError as e:
        logging.error(f"Errore nella lettura di config.json: {e}")
        raise

def load_sent_notifications():
    """Carica la lista degli URL già notificati da sent_notifications.json"""
    if os.path.exists(NOTIFICATIONS_FILE):
        try:
            with open(NOTIFICATIONS_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception as e:
            logging.warning(f"Impossibile leggere {NOTIFICATIONS_FILE}, inizializzazione vuota: {e}")
    return set()

def save_sent_notifications(sent_urls):
    """Salva la lista degli URL notificati su sent_notifications.json"""
    try:
        with open(NOTIFICATIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(list(sent_urls), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error(f"Errore durante il salvataggio delle notifiche inviate: {e}")

# Integrazione API Telegram
def send_telegram_message(token, chat_id, message):
    """Invia un messaggio formattato in Markdown a Telegram"""
    set_telegram_token_for_redaction(token)
    message = redact_telegram_token(message, token)

    # Verifica se i parametri sono placeholder di default
    if not token or "INSERISCI" in token or not chat_id or "INSERISCI" in chat_id:
        logging.warning("Notifica Telegram non inviata: Token o Chat ID non configurati correttamente in config.json.")
        print(f"\n[Telegram Simulation] Messaggio:\n{message}\n")
        return False
        
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": False
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            logging.info("Messaggio Telegram inviato con successo.")
            return True
        else:
            logging.error(f"Errore risposta Telegram ({response.status_code}): {response.text}")
    except Exception as e:
        logging.error(f"Errore di connessione a Telegram: {e}")
    return False

def check_keywords(text, keywords):
    """Verifica se il testo contiene almeno una delle parole chiave (case-insensitive)"""
    if not text:
        return False
    text_lower = text.lower()
    for kw in keywords:
        # Usiamo espressioni regolari per matchare parole intere o parti
        if re.search(r'\b' + re.escape(kw.lower()) + r'\b', text_lower) or kw.lower() in text_lower:
            return True
    return False

def check_part_time(title, description):
    """Verifica se l'annuncio fa riferimento a posizioni part-time (sotto le 24 ore settimanali)"""
    text_to_check = f"{title} {description}".lower()
    
    # Parole chiave indicative del part-time
    pt_keywords = ["part-time", "part time", "parttime", "tutorato", "150 ore", "collaborazione studentesca", "co.co.co"]
    for kw in pt_keywords:
        if kw in text_to_check:
            return True, "Parola chiave part-time trovata"
            
    # Ricerca di indicazioni orarie numeriche inferiori o uguali a 24 ore (es: "20 ore", "20h", "18 ore settimanali")
    # Esclude orari tipici full-time (es: 40 ore, 38 ore)
    hour_match = re.search(r'\b([1-9]|1[0-9]|2[0-4])\s*(?:ore|h)\b', text_to_check)
    if hour_match:
        return True, f"Indicazione oraria trovata: {hour_match.group(0)}"
        
    return False, ""

def parse_relative_date(date_text):
    """Utility per calcolare la data da stringhe relative (comuni su Indeed o LinkedIn)"""
    today = date.today()
    date_text_lower = date_text.lower()
    
    if any(x in date_text_lower for x in ["oggi", "fresco", "just posted", "attivo oggi", "ora", "minutes ago", "hours ago"]):
        return today
    if any(x in date_text_lower for x in ["ieri", "1 giorno fa", "1 day ago"]):
        return today - timedelta(days=1)
        
    # Cerca numeri generici di giorni fa (es. "3 giorni fa", "5 days ago")
    num_match = re.search(r'(\d+)\s+(?:giorn|day|tag)', date_text_lower)
    if num_match:
        days = int(num_match.group(1))
        return today - timedelta(days=days)
        
    # Cerca indicazioni di settimane
    week_match = re.search(r'(\d+)\s+(?:settiman|week)', date_text_lower)
    if week_match:
        weeks = int(week_match.group(1))
        return today - timedelta(weeks=weeks)
        
    # In caso non si riesca a dedurre, si restituisce la data odierna come fallback prudente o None
    return None

# ==================== SCRAPER 1: LINKEDIN ====================
def scrape_linkedin(keywords, location, max_days):
    """Scrape delle offerte di lavoro pubbliche di LinkedIn"""
    logging.info(f"Avvio scraping LinkedIn (Località: {location})...")
    results = []
    
    # Headers per simulare browser reale ed evitare blocchi immediati
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.linkedin.com/jobs/search",
        "Connection": "keep-alive"
    }

    # Interroghiamo LinkedIn per ogni parola chiave per essere più mirati
    for keyword in keywords:
        logging.info(f"LinkedIn: Ricerca per parola chiave '{keyword}'")
        # seeMoreJobPostings restituisce frammenti HTML di job card
        url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        params = {
            "keywords": keyword,
            "location": location,
            "start": 0
        }
        
        try:
            response = requests.get(url, params=params, headers=headers, timeout=15)
            if response.status_code != 200:
                logging.warning(f"Risposta LinkedIn non corretta per '{keyword}': Status {response.status_code}")
                continue
                
            soup = BeautifulSoup(response.text, "html.parser")
            cards = soup.find_all("li")
            logging.info(f"LinkedIn: Trovate {len(cards)} potenziali offerte per '{keyword}'")
            
            for card in cards:
                # Estrazione del Titolo
                title_el = card.find(class_=lambda x: x and 'title' in x)
                title = title_el.get_text(strip=True) if title_el else "N/A"
                
                # Estrazione dell'Azienda
                company_el = card.find(class_=lambda x: x and 'subtitle' in x)
                company = company_el.get_text(strip=True) if company_el else "N/A"
                
                # Estrazione della Località
                loc_el = card.find(class_=lambda x: x and 'location' in x)
                card_loc = loc_el.get_text(strip=True) if loc_el else "N/A"
                
                # Estrazione del Link
                link_el = card.find("a", href=True)
                link = link_el["href"] if link_el else ""
                # Pulizia link rimuovendo i parametri di tracciamento
                if link:
                    link = link.split("?")[0]
                
                # Estrazione Data
                time_el = card.find("time")
                pub_date = None
                date_str = "N/A"
                if time_el:
                    date_str = time_el.get_text(strip=True)
                    datetime_attr = time_el.get("datetime")
                    if datetime_attr:
                        try:
                            pub_date = datetime.strptime(datetime_attr, "%Y-%m-%d").date()
                        except ValueError:
                            pub_date = parse_relative_date(date_str)
                    else:
                        pub_date = parse_relative_date(date_str)
                
                # Applica filtro località
                if location.lower() not in card_loc.lower():
                    continue
                    
                # Applica filtro data
                if pub_date:
                    days_ago = (date.today() - pub_date).days
                    if days_ago > max_days:
                        continue
                
                # Aggiunge ai risultati temporanei (da filtrare ulteriormente con keywords globali)
                results.append({
                    "title": title,
                    "company": company,
                    "location": card_loc,
                    "link": link,
                    "date_posted": pub_date.strftime("%d/%m/%Y") if pub_date else date_str,
                    "pub_date": pub_date,
                    "source": "LinkedIn"
                })
            # Ritardo tra le interrogazioni per le diverse parole chiave per non insospettire il server
            time.sleep(1.5)
        except Exception as e:
            logging.error(f"Errore durante lo scraping di LinkedIn per '{keyword}': {e}")
            
    return results

# ==================== SCRAPER 2: INDEED ====================
def scrape_indeed(keywords, location, max_days):
    """Scrape delle offerte di lavoro di Indeed con headers ed eccezione controllata in caso di 403"""
    logging.info(f"Avvio scraping Indeed (Località: {location})...")
    results = []
    
    # Headers molto realistici
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }
    
    for keyword in keywords:
        logging.info(f"Indeed: Ricerca per parola chiave '{keyword}'")
        # Format URL
        url = f"https://it.indeed.com/jobs"
        params = {
            "q": keyword,
            "l": location,
            "fromage": max_days
        }
        
        try:
            response = requests.get(url, params=params, headers=headers, timeout=12)
            if response.status_code == 403:
                logging.warning("Indeed ha risposto con codice 403 (Bypass di Cloudflare fallito). La richiesta è stata bloccata.")
                # Saltiamo Indeed ed evitiamo di bloccare il resto del codice
                break
            elif response.status_code != 200:
                logging.warning(f"Indeed ha risposto con status code {response.status_code} per la keyword '{keyword}'")
                continue
                
            soup = BeautifulSoup(response.text, "html.parser")
            # Cerca i contenitori delle offerte di lavoro
            cards = soup.find_all("div", class_="job_seen_beacon")
            logging.info(f"Indeed: Trovate {len(cards)} potenziali offerte per '{keyword}'")
            
            for card in cards:
                # Titolo e Link
                title_el = card.find("a", class_="jcs-JobTitle")
                title = title_el.get_text(strip=True) if title_el else "N/A"
                link = ""
                if title_el and title_el.get("href"):
                    link = "https://it.indeed.com" + title_el["href"]
                    # Pulisce link dai parametri
                    link = link.split("?")[0]
                    
                # Azienda
                company_el = card.find("span", class_="companyName") or card.find(data_testid="company-name")
                company = company_el.get_text(strip=True) if company_el else "N/A"
                
                # Località
                loc_el = card.find("div", class_="companyLocation") or card.find(data_testid="text-location")
                card_loc = loc_el.get_text(strip=True) if loc_el else "N/A"
                
                # Data
                date_el = card.find("span", class_="date")
                date_str = date_el.get_text(strip=True) if date_el else "N/A"
                pub_date = parse_relative_date(date_str)
                
                # Applica filtro località
                if location.lower() not in card_loc.lower():
                    continue
                    
                # Applica filtro data
                if pub_date:
                    days_ago = (date.today() - pub_date).days
                    if days_ago > max_days:
                        continue
                        
                results.append({
                    "title": title,
                    "company": company,
                    "location": card_loc,
                    "link": link,
                    "date_posted": pub_date.strftime("%d/%m/%Y") if pub_date else date_str,
                    "pub_date": pub_date,
                    "source": "Indeed"
                })
            # Ritardo tra le interrogazioni per le diverse parole chiave per non insospettire il server
            time.sleep(1.5)
        except Exception as e:
            logging.error(f"Errore durante lo scraping di Indeed per '{keyword}': {e}")
            
    return results

# ==================== SCRAPER 3: LAVOROPIÙ ====================
def scrape_lavoropiu(location, max_days):
    """Scrape del portale lavoropiu.it con analisi JSON-LD strutturato"""
    logging.info(f"Avvio scraping Lavoropiù (Località: {location})...")
    results = []
    
    url = f"https://www.lavoropiu.it/offerte-di-lavoro/"
    params = {
        "location": location
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "it-IT,it;q=0.8,en-US;q=0.5,en;q=0.3",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=15)
        if response.status_code != 200:
            logging.error(f"Lavoropiù ha risposto con codice {response.status_code}")
            return results
            
        soup = BeautifulSoup(response.text, "html.parser")
        articles = soup.find_all("article")
        
        # Estraiamo tutti i blocchi JSON-LD di tipo JobPosting nella pagina
        ld_json_blocks = soup.find_all("script", type="application/ld+json")
        job_postings = []
        for block in ld_json_blocks:
            try:
                data = json.loads(block.string.strip())
                if isinstance(data, dict) and data.get("@type") == "JobPosting":
                    job_postings.append(data)
            except Exception:
                continue
                
        logging.info(f"Lavoropiù: Trovati {len(articles)} articoli ed {len(job_postings)} metadati JobPosting")
        
        # Mappiamo gli articoli ai dati JSON-LD.
        # Gli articoli contengono il link all'offerta, i blocchi JSON-LD contengono i dettagli strutturati (es. data).
        for i, article in enumerate(articles):
            # Cerca il link dell'annuncio
            link_el = article.find("a", href=True)
            link = link_el["href"] if link_el else ""
            if not link or "/offerta/" not in link:
                # Cerca qualsiasi link all'interno del pulsante "Scopri"
                discover_el = article.find("a", class_=lambda x: x and "ma-btn" in x, href=True)
                if discover_el:
                    link = discover_el["href"]
            
            # Se abbiamo un JobPosting associato a questa posizione (stesso ordine della pagina)
            if i < len(job_postings):
                job_data = job_postings[i]
                title = job_data.get("title", "N/A")
                date_str = job_data.get("datePosted", "")
                
                # Parsing della data di inserimento
                pub_date = None
                if date_str:
                    try:
                        pub_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    except ValueError:
                        pub_date = None
                        
                # Estraiamo la descrizione (contiene info sull'orario e sui requisiti)
                description_html = job_data.get("description", "")
                description = BeautifulSoup(description_html, "html.parser").get_text(separator=" ", strip=True) if description_html else ""
                
                # Estraiamo l'orario se definito
                employment_type = job_data.get("employmentType", "N/A")
                
                # Verifica data
                if pub_date:
                    days_ago = (date.today() - pub_date).days
                    if days_ago > max_days:
                        continue
                
                results.append({
                    "title": title,
                    "company": "Lavoropiù",
                    "location": location,
                    "link": link,
                    "date_posted": pub_date.strftime("%d/%m/%Y") if pub_date else (date_str if date_str else "N/A"),
                    "pub_date": pub_date,
                    "description": description,
                    "source": "Lavoropiù"
                })
            else:
                # Fallback se non ci sono abbastanza metadati JSON-LD
                title_el = article.find("h3")
                title = title_el.get_text(strip=True) if title_el else "N/A"
                results.append({
                    "title": title,
                    "company": "Lavoropiù",
                    "location": location,
                    "link": link,
                    "date_posted": "N/A",
                    "pub_date": None,
                    "description": "",
                    "source": "Lavoropiù"
                })
    except Exception as e:
        logging.error(f"Errore durante lo scraping di Lavoropiù: {e}")
        
    return results

# ==================== SCRAPER 4: UNIVERSITÀ DI BOLOGNA (UNIBO) ====================
def scrape_unibo(keywords, max_days):
    """Scrape dei bandi di collaborazione studentesca "150 ore" o tutorati sul sito unibo.it"""
    logging.info("Avvio scraping Università di Bologna (UNIBO)...")
    results = []
    
    # 1. Carica il feed RSS per costruire una mappa di date di pubblicazione per i bandi più recenti
    rss_url = "https://bandi.unibo.it/agevolazioni/opportunita/rss.xml"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
    }
    
    rss_dates = {}
    try:
        import xml.etree.ElementTree as ET
        import email.utils
        rss_resp = requests.get(rss_url, headers=headers, timeout=10)
        if rss_resp.status_code == 200:
            root = ET.fromstring(rss_resp.content)
            items = root.findall(".//item")
            for item in items:
                link_val = item.find("link")
                pub_date_el = item.find("pubDate")
                if link_val is not None and pub_date_el is not None:
                    try:
                        dt = email.utils.parsedate_to_datetime(pub_date_el.text)
                        rss_dates[link_val.text.strip()] = dt.date()
                    except Exception:
                        pass
            logging.info(f"UNIBO: Mappate {len(rss_dates)} date di pubblicazione dal feed RSS.")
    except Exception as e:
        logging.warning(f"Impossibile leggere il feed RSS di UNIBO per le date: {e}")

    # 2. Carica la pagina HTML principale delle opportunità
    url = "https://bandi.unibo.it/agevolazioni/opportunita"
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            logging.error(f"UNIBO ha risposto con codice {response.status_code}")
            return results
            
        soup = BeautifulSoup(response.text, "html.parser")
        cards = soup.find_all("div", class_="manifesto-card")
        logging.info(f"UNIBO: Trovati {len(cards)} bandi attivi")
        
        for card in cards:
            title_el = card.find("h3")
            title = title_el.get_text(strip=True) if title_el else "N/A"
            
            # Cerca il link del bando
            link_el = card.find("a", href=True)
            link = link_el["href"] if link_el else ""
            if not link.startswith("http"):
                link = "https://bandi.unibo.it" + link
                
            # Estrae la data di scadenza (mostrata sulla scheda del bando)
            deadline_el = card.find(class_="details-icon")
            deadline_text = deadline_el.get_text(strip=True) if deadline_el else "N/A"
            
            # Raccoglie i dettagli dei filtri per formare una descrizione preliminare
            details_list = card.find("ul", class_="details")
            details_text = details_list.get_text(separator=" | ", strip=True) if details_list else ""
            
            # Verifica preliminare delle keywords sul titolo o dettagli per evitare richieste superflue
            title_desc_match = check_keywords(f"{title} {details_text}", keywords)
            if not title_desc_match:
                continue
                
            pub_date = None
            date_posted_str = "N/A"
            
            # Prova prima a recuperare la data dal feed RSS mappato
            if link in rss_dates:
                pub_date = rss_dates[link]
                date_posted_str = pub_date.strftime("%d/%m/%Y")
                logging.info(f"UNIBO: Data trovata in RSS per '{title}': {date_posted_str}")
            else:
                # Se non c'è nel feed RSS, effettuiamo lo scraping del dettaglio per verificare la DATA DI PUBBLICAZIONE dal Protocollo
                snippet_url = f"{link}/scheda_snippet"
                try:
                    snippet_resp = requests.get(snippet_url, headers=headers, timeout=10)
                    if snippet_resp.status_code == 200:
                        snippet_soup = BeautifulSoup(snippet_resp.text, "html.parser")
                        details_items = snippet_soup.find_all("li")
                        for item in details_items:
                            item_text = item.get_text(strip=True)
                            if "N. protocollo:" in item_text:
                                date_match = re.search(r'del\s+(\d{2}/\d{2}/\d{4})', item_text)
                                if date_match:
                                    date_str = date_match.group(1)
                                    try:
                                        pub_date = datetime.strptime(date_str, "%d/%m/%Y").date()
                                        date_posted_str = pub_date.strftime("%d/%m/%Y")
                                        logging.info(f"UNIBO: Data trovata nel Protocollo per '{title}': {date_posted_str}")
                                    except ValueError:
                                        pass
                                    break
                except Exception as e:
                    logging.warning(f"Impossibile scaricare la scheda di dettaglio per {link}: {e}")
            
            # Applica filtro data
            if pub_date:
                days_ago = (date.today() - pub_date).days
                if days_ago > max_days:
                    continue
                
            results.append({
                "title": title,
                "company": "Università di Bologna (UNIBO)",
                "location": "Bologna",
                "link": link,
                "date_posted": date_posted_str,
                "pub_date": pub_date,
                "description": f"Dettagli: {details_text} - Scadenza: {deadline_text}",
                "source": "UNIBO (150 Ore / Tutorato)"
            })
            
    except Exception as e:
        logging.error(f"Errore durante lo scraping dell'Università di Bologna: {e}")
        
    return results

# ==================== FUNZIONE PRINCIPALE ====================
def save_config(config):
    """Salva la configurazione modificata su config.json"""
    try:
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        logging.info("Configurazione config.json aggiornata con successo.")
    except Exception as e:
        logging.error(f"Errore durante il salvataggio di config.json: {e}")

def run_scraping_cycle(config):
    """Esegue un ciclo completo di scraping delle offerte di lavoro e invia le notifiche"""
    telegram_token = config.get("TELEGRAM_BOT_TOKEN")
    set_telegram_token_for_redaction(telegram_token)
    telegram_chat_id = config.get("TELEGRAM_CHAT_ID")
    keywords = config.get("KEYWORDS", [])
    location = config.get("LOCATION", "Bologna")
    max_days_ago = config.get("MAX_DAYS_AGO", 3)
    
    logging.info(f"Avvio ciclo di scraping: Località='{location}', Parole Chiave={keywords}, Massimo giorni fa={max_days_ago}")
    
    sent_urls = load_sent_notifications()
    logging.info(f"Caricati {len(sent_urls)} URL già notificati dallo storico.")
    
    all_raw_jobs = []
    
    # 1. Lavoropiù
    try:
        lavoropiu_jobs = scrape_lavoropiu(location, max_days_ago)
        all_raw_jobs.extend(lavoropiu_jobs)
        logging.info(f"Lavoropiù: Raccolte {len(lavoropiu_jobs)} offerte.")
    except Exception as e:
        logging.error(f"Errore fatale nello scraping di Lavoropiù: {e}")
        
    time.sleep(3.0)
        
    # 2. LinkedIn
    try:
        linkedin_jobs = scrape_linkedin(keywords, location, max_days_ago)
        all_raw_jobs.extend(linkedin_jobs)
        logging.info(f"LinkedIn: Raccolte {len(linkedin_jobs)} offerte.")
    except Exception as e:
        logging.error(f"Errore fatale nello scraping di LinkedIn: {e}")
        
    time.sleep(3.0)
        
    # 3. UNIBO
    try:
        unibo_jobs = scrape_unibo(keywords, max_days_ago)
        all_raw_jobs.extend(unibo_jobs)
        logging.info(f"UNIBO: Raccolte {len(unibo_jobs)} offerte.")
    except Exception as e:
        logging.error(f"Errore fatale nello scraping di UNIBO: {e}")
        
    time.sleep(3.0)
        
    # 4. Indeed
    try:
        indeed_jobs = scrape_indeed(keywords, location, max_days_ago)
        all_raw_jobs.extend(indeed_jobs)
        logging.info(f"Indeed: Raccolte {len(indeed_jobs)} offerte.")
    except Exception as e:
        logging.error(f"Errore fatale nello scraping di Indeed: {e}")
        
    logging.info(f"Scraping completato. Offerte grezze totali raccolte: {len(all_raw_jobs)}")
    
    valid_jobs = []
    for job in all_raw_jobs:
        link = job.get("link")
        if not link or link in sent_urls:
            continue
            
        title = job.get("title", "")
        description = job.get("description", "")
        
        if not check_keywords(f"{title} {description}", keywords):
            continue
            
        is_pt, pt_reason = check_part_time(title, description)
        job["is_part_time"] = is_pt
        job["part_time_note"] = pt_reason if is_pt else ""
        
        valid_jobs.append(job)
        
    valid_jobs.sort(key=lambda x: x.get("is_part_time", False), reverse=True)
    
    logging.info(f"Trovate {len(valid_jobs)} nuove offerte che soddisfano i criteri.")
    
    new_notified_count = 0
    for job in valid_jobs:
        link = job.get("link")
        pt_flag = "⭐ *[PART-TIME PRIORITARIO]*" if job.get("is_part_time") else "💼 *Full-time / Altro*"
        pt_detail = f"\n⚠️ *Dettaglio Orario*: {job['part_time_note']}" if job.get("is_part_time") else ""
        
        message = (
            f"🔔 *NUOVA OFFERTA DI LAVORO TROVATA!*\n\n"
            f"📌 *Titolo*: {job['title']}\n"
            f"🏢 *Azienda*: {job['company']}\n"
            f"📍 *Località*: {job['location']}\n"
            f"📅 *Data pubblicazione*: {job['date_posted']}\n"
            f"🔗 *Fonte*: {job['source']}\n"
            f"Orario: {pt_flag}{pt_detail}\n\n"
            f"🔎 [Vedi Annuncio]({link})"
        )
        
        send_telegram_message(telegram_token, telegram_chat_id, message)
        sent_urls.add(link)
        new_notified_count += 1
        
    save_sent_notifications(sent_urls)
    logging.info(f"Ciclo terminato. Inviate {new_notified_count} nuove notifiche.")
    return new_notified_count

def handle_command(text, token, chat_id, config):
    """Gestisce le risposte ai vari comandi Telegram dell'utente"""
    parts = text.split(maxsplit=1)
    command = parts[0].lower()
    args = parts[1].strip() if len(parts) > 1 else ""
    
    if command in ["/start", "/help"]:
        help_msg = (
            "🤖 *Benvenuto nell'Agente di Scraping Offerte!*\n\n"
            "Puoi controllarmi inviando i seguenti comandi:\n"
            "🔍 `/cerca` o `/run` - Avvia lo scraping manuale immediato.\n"
            "📋 `/keywords` - Mostra le parole chiave attuali.\n"
            "➕ `/add <parola>` - Aggiunge una nuova parola chiave.\n"
            "❌ `/remove <parola>` - Rimuove una parola chiave.\n"
            "🧹 `/clear` - Svuota lo storico degli annunci notificati.\n"
        )
        send_telegram_message(token, chat_id, help_msg)
        
    elif command in ["/cerca", "/run"]:
        send_telegram_message(token, chat_id, "⏳ *Avvio dello scraping delle offerte in corso...*")
        try:
            # Ricarica la configurazione per avere keywords aggiornate a runtime
            fresh_config = load_config()
            new_count = run_scraping_cycle(fresh_config)
            send_telegram_message(
                token, 
                chat_id, 
                f"✅ *Scraping completato!*\n"
                f"Trovate ed inviate *{new_count}* nuove offerte."
            )
        except Exception as e:
            send_telegram_message(token, chat_id, f"❌ Errore durante lo scraping: {e}")
            
    elif command == "/keywords":
        kw_list = config.get("KEYWORDS", [])
        if kw_list:
            msg = "📋 *Parole chiave attuali*:\n" + "\n".join([f"- `{kw}`" for kw in kw_list])
        else:
            msg = "📋 Nessuna parola chiave configurata."
        send_telegram_message(token, chat_id, msg)
        
    elif command == "/add":
        if not args:
            send_telegram_message(token, chat_id, "⚠️ Specificare la parola da aggiungere. Es: `/add sviluppatore`")
            return
            
        kw_list = config.get("KEYWORDS", [])
        if args.lower() in [k.lower() for k in kw_list]:
            send_telegram_message(token, chat_id, f"⚠️ La parola chiave *'{args}'* è già presente.")
        else:
            kw_list.append(args)
            config["KEYWORDS"] = kw_list
            save_config(config)
            send_telegram_message(token, chat_id, f"✅ Parola chiave *'{args}'* aggiunta con successo!")
            
    elif command == "/remove":
        if not args:
            send_telegram_message(token, chat_id, "⚠️ Specificare la parola da rimuovere. Es: `/remove sviluppatore`")
            return
            
        kw_list = config.get("KEYWORDS", [])
        match = None
        for kw in kw_list:
            if kw.lower() == args.lower():
                match = kw
                break
                
        if match:
            kw_list.remove(match)
            config["KEYWORDS"] = kw_list
            save_config(config)
            send_telegram_message(token, chat_id, f"✅ Parola chiave *'{match}'* rimossa con successo!")
        else:
            send_telegram_message(token, chat_id, f"⚠️ La parola chiave *'{args}'* non è presente nella lista.")
            
    elif command == "/clear":
        if os.path.exists(NOTIFICATIONS_FILE):
            try:
                os.remove(NOTIFICATIONS_FILE)
                send_telegram_message(token, chat_id, "🧹 Storico delle notifiche ripulito con successo.")
            except Exception as e:
                send_telegram_message(token, chat_id, f"❌ Errore durante la pulizia dello storico: {e}")
        else:
            send_telegram_message(token, chat_id, "🧹 Lo storico è già vuoto.")
            
    else:
        send_telegram_message(token, chat_id, "❓ Comando non riconosciuto. Scrivi `/help` per la lista dei comandi disponibili.")

def listen_telegram_commands(token, chat_id, config):
    """Ciclo infinito di ascolto dei comandi Telegram tramite getUpdates"""
    set_telegram_token_for_redaction(token)
    offset = None
    logging.info("Bot in ascolto continuo dei comandi su Telegram...")
    while True:
        try:
            url = f"https://api.telegram.org/bot{token}/getUpdates"
            params = {"timeout": 30}
            if offset:
                params["offset"] = offset
                
            response = requests.get(url, params=params, timeout=35)
            if response.status_code != 200:
                logging.warning(f"Errore getUpdates ({response.status_code}): {response.text}")
                time.sleep(5)
                continue
                
            data = response.json()
            if not data.get("ok"):
                logging.warning(f"Risposta getUpdates non OK: {data}")
                time.sleep(5)
                continue
                
            for update in data.get("result", []):
                offset = update.get("update_id") + 1
                
                message = update.get("message")
                if not message:
                    continue
                    
                chat = message.get("chat")
                if not chat:
                    continue
                    
                msg_chat_id = str(chat.get("id"))
                if msg_chat_id != str(chat_id):
                    # Salta messaggi non autorizzati
                    logging.warning(f"Ignorato messaggio proveniente da chat ID non autorizzato: {msg_chat_id}")
                    continue
                    
                text = message.get("text", "").strip()
                if not text:
                    continue
                    
                handle_command(text, token, chat_id, config)
                
        except Exception as e:
            logging.error(f"Errore nel ciclo di polling: {e}")
            time.sleep(5)

def main():
    logging.info("=== Avvio dell'Agente di Scraping delle Offerte di Lavoro ===")
    
    # Carica la configurazione iniziale
    config = load_config()
    token = config.get("TELEGRAM_BOT_TOKEN")
    set_telegram_token_for_redaction(token)
    chat_id = config.get("TELEGRAM_CHAT_ID")
    
    # Verifica se Telegram è correttamente configurato
    is_telegram_configured = token and "INSERISCI" not in token and chat_id and "INSERISCI" not in chat_id
    
    if is_telegram_configured:
        logging.info("Telegram configurato correttamente. Avvio in modalità Bot Telegram Interattivo.")
        send_telegram_message(token, chat_id, "🤖 *Bot online e pronto!* Scrivi `/help` per vedere i comandi disponibili.")
        listen_telegram_commands(token, chat_id, config)
    else:
        logging.warning("Telegram NON configurato. Esecuzione di una scansione singola in modalità simulazione.")
        run_scraping_cycle(config)

if __name__ == "__main__":
    main()

