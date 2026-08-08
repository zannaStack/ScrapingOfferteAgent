@echo off
title Agente di Scraping Offerte di Lavoro
echo =======================================================
echo     Avvio dell'Agente di Scraping Offerte di Lavoro
echo =======================================================
echo.

:: Verifica che Python sia installato nel sistema
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRORE] Python non e installato o non e configurato nelle variabili d'ambiente PATH.
    echo Scarica Python da https://www.python.org ed esegui l'installazione selezionando
    echo l'opzione "Add Python to PATH".
    echo.
    goto end
)

:: Esegue lo script Python dell'agente in modalità interattiva
echo Bot Telegram Interattivo in ascolto continuo...
echo [Consiglio] Tieni questa finestra aperta per consentire al Bot di rispondere.
echo [Consiglio] Puoi controllare il bot da Telegram usando i comandi (es. /help, /cerca).
echo Per fermare il bot, chiudi questa finestra o premi CTRL+C.
echo.
python "%~dp0agent.py"

:end
echo.
echo =======================================================
echo Esecuzione completata.
echo Premere un tasto qualsiasi per chiudere questa finestra.
echo =======================================================
pause >nul
