# UniBo & Job Opportunities - Telegram Scraping Agent

Agente Python per monitorare bandi universitari, offerte di lavoro e tirocini a Bologna e inviare notifiche tramite Telegram.

## Funzionalità

- Raccoglie annunci da UniBo, LinkedIn, Indeed e Lavoropiù.
- Filtra gli annunci per parole chiave, località e data.
- Evita le notifiche duplicate usando `sent_notifications.json`.
- Invia notifiche e accetta comandi tramite un bot Telegram.

## Requisiti

- Python 3.10 o successivo
- Dipendenze elencate in `requirements.txt`

## Installazione

```bash
git clone https://github.com/zannaStack/ScrapingOfferteAgent.git
cd ScrapingOfferteAgent
python -m venv .venv
```

Attiva l'ambiente virtuale e installa le dipendenze:

```bash
# Windows
.venv\Scripts\activate

# Linux o macOS
source .venv/bin/activate

python -m pip install -r requirements.txt
```

## Configurazione

Copia `config.example.json` in `config.json` e inserisci il token del bot Telegram e la chat ID. Il file `config.json` è escluso da Git.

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

## Avvio

```bash
python agent.py
```

Su Windows è disponibile anche `run_agent.bat`. I comandi Telegram supportati sono `/status`, `/keywords`, `/run`, `/add`, `/remove` e `/clear`.

## Autore

Fabio Zanetti

Portfolio: [fabiozanetti.it](https://www.fabiozanetti.it)

GitHub: [@zannaStack](https://github.com/zannaStack)
