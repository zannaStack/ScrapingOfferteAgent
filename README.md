# 🤖 UniBo & Job Opportunities - Telegram Scraping Agent

> Agente autonomo in Python per il monitoraggio continuo di bandi universitari (UniBo), offerte di lavoro e tirocini a Bologna, con notifiche push e comandi interattivi su Telegram.

---

## 🎯 Il Problema Risolto

Per uno studente universitario di Ingegneria Informatica a Bologna, consultare periodicamente molteplici portali (bandi di ateneo, LinkedIn Jobs, Indeed, agenzie locali) per tirocini e collaborazioni part-time è un processo frammentato e dispendioso.

Questo agente automatizza interamente la pipeline:
1. Effettua **scraping periodico** da sorgenti multiple;
2. Applica **filtri euristici** per parole chiave, sede geografica (Bologna) e freschezza temporale;
3. Previene notifiche duplicate tramite un layer di deduplicazione su file;
4. Invia notifiche istantanee formattate su uno smartphone via **Telegram Bot**;
5. Riceve **comandi interattivi** in chat per consultare lo stato o aggiornare i parametri.

---

## 🛠️ Architettura e Stack Tecnologico

- **Linguaggio**: Python 3.10+
- **Librerie di Rete & Parsing**: `requests`, `BeautifulSoup4`
- **Sorgenti Monitorate**:
  - Feed RSS & portale web ufficiale **Bandi UniBo** (`bandi.unibo.it`)
  - **LinkedIn Jobs Guest API**
  - **Indeed Italia**
  - **Lavoropiù**
- **Persistenza & Deduplicazione**: JSON (`sent_notifications.json`)
- **Logging**: Modulo nativo `logging` con output formattato su file (`agent.log`) e console con encoding UTF-8.

---

## 🚀 Installazione e Avvio Rapido

### 1. Clona il repository
```bash
git clone https://github.com/zannaStack/scraping-offerte-agent.git
cd scraping-offerte-agent
```

### 2. Crea un ambiente virtuale e installa le dipendenze
```bash
python -m venv venv
# Su Windows:
venv\Scripts\activate
# Su Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configura le credenziali Telegram
Copia il file di configurazione di esempio:
```bash
copy config.example.json config.json
```
Apri `config.json` e inserisci il tuo **Token Telegram** (creato con [@BotFather](https://t.me/BotFather)) e la tua **Chat ID** (ottenibile tramite [@userinfobot](https://t.me/userinfobot)):

```json
{
  "TELEGRAM_BOT_TOKEN": "IL_TUO_TOKEN_TELEGRAM",
  "TELEGRAM_CHAT_ID": "LA_TUA_CHAT_ID",
  "KEYWORDS": [
    "studente",
    "tirocinio",
    "stage",
    "ingegneria informatica",
    "sviluppatore",
    "part-time"
  ],
  "LOCATION": "Bologna",
  "MAX_DAYS_AGO": 3
}
```

### 4. Avvia l'Agente
```bash
python agent.py
```
*(Su Windows è disponibile anche il file batch preconfigurato `run_agent.bat`).*

---

## 💬 Comandi Telegram Supportati

L'agente implementa un listener in background con polling asincrono su Telegram:
- `/status` — Mostra lo stato di attività dell'agente e il conteggio delle notifiche memorizzate.
- `/keywords` — Mostra l'elenco delle parole chiave attive.
- `/run` — Forza un ciclo immediato di scraping e controllo.

---

## 🛡️ Sicurezza & Best Practice
- Le credenziali del bot Telegram non vengono mai versionate: `config.json` è escluso via `.gitignore`.
- Rispettati intervalli di polling regolari e header User-Agent per query responsabili.

---

## 👤 Autore
**Fabio Zanetti**  
Studente di Ingegneria Informatica @ Università di Bologna  
- Portfolio: [fabiozanetti.it](https://fabiozanetti-it.vercel.app)  
- GitHub: [@zannaStack](https://github.com/zannaStack)
