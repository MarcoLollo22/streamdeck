# Il tuo stream deck

Uno schermo da toccare con pulsanti, temperature del PC, musica, giochi e timer di studio.

## Come iniziare

Serve un PC con **Windows 10 o 11** e una connessione a Internet.

### [⬇ Scarica StreamDeck.exe](https://github.com/MarcoLollo22/streamdeck/releases/latest/download/StreamDeck.exe)

Stai leggendo dal telefono? Apri `github.com/MarcoLollo22/streamdeck` sul PC.

1. Collega lo schermo al PC con il cavo USB della scatola.
2. Apri **StreamDeck.exe**. Windows può dire che non riconosce l'app, perché è fatta in casa e non ha una firma a pagamento: premi **Ulteriori informazioni**, poi **Esegui comunque**.
3. Premi **OK**. Da qui continui sullo schermo dello stream deck.

![I pulsanti della configurazione guidata](immagini/guida.png)

Tocca solo quello che ti interessa. Il pulsante diventa giallo mentre lavora, verde quando ha finito, rosso se qualcosa non va: in quel caso toccalo di nuovo. Se Windows chiede il permesso, premi **Sì**.

| Pulsante | Cosa fa |
|---|---|
| **Temperature** | Installa LibreHardwareMonitor e il driver PawnIO, che leggono la temperatura del processore, e li fa partire con Windows |
| **FPS nei giochi** | Installa RivaTuner Statistics Server. Aprilo dal menu Start prima di giocare |
| **Meteo** | Ti chiede la città, sullo schermo del PC |
| **Avvio col PC** | Fa partire lo stream deck insieme a Windows |
| **Discord, Spotify, OBS Studio** | Installa il programma |

Quando hai fatto, tocca **Ho finito**.

> **FPS e giochi online:** alcuni giochi con anticheat non accettano RivaTuner. Se un gioco non parte, chiudilo: il resto funziona lo stesso.

## Come si usa

- **Scorri di lato** per passare tra pulsanti, dashboard, gioco, musica e studio.
- Il tasto arancione **Stream deck** riporta sempre ai pulsanti.
- Quando apri un gioco, la sua schermata compare da sola.
- La schermata Musica segue l'app di **Spotify** aperta sul PC. Con Spotify Premium puoi seguire anche il telefono: dal menu dell'icona scegli **Collega l'account Spotify**.
- Se non usi il PC per 5 minuti parte il salvaschermo. Muovi il mouse per tornare.

L'icona arancione vicino all'orologio di Windows apre il menu: istruzioni, avvio con Windows, calibrazione, disinstallazione.

## Cambiare i pulsanti

Dal menu dell'icona scegli **Cambia i pulsanti**, modifica il testo e salva: lo schermo si aggiorna da solo. Ogni pagina ha 12 posti e ogni pulsante ha una di queste azioni:

- `"apri"`: programma, cartella o sito. Nei percorsi raddoppia le barre: `"C:\\Giochi\\gioco.exe"`. Per Steam: `"steam://rungameid/NUMERO"`.
- `"tasti"`: scorciatoia, ad esempio `"ctrl+shift+m"`. Speciali: `play`, `traccia_succ`, `traccia_prec`, `muto`, `volume_su`, `volume_giu`, `f13`...`f24`.
- `"comando"`: comando di Windows.
- `"pagina"`: un'altra pagina, o `"dashboard"`.

Icone: play, start, pause, next, prev, volup, voldown, mute, mic, game, chat, web, music, folder, back, camera, rec, lock, chart, code, screen, save, reset, grid.

**Muto Discord e OBS:** quei pulsanti inviano i tasti da F13 a F20, che le tastiere normali non hanno. Quando Discord o OBS ti chiedono la scorciatoia, tocca il pulsante sul deck. In Discord: Impostazioni utente > Combinazioni tasti > aggiungi **Attiva/disattiva muto**, registra, poi esci dalle impostazioni.

**Hai una stampante Bambu Lab?** In `stampante` metti `"mostra": true` e compila `ip`, `codice` e `seriale`: li trovi nelle impostazioni della stampante. Poi chiudi e riapri il programma. Il codice dà accesso alla stampante, quindi non condividere quel file.

## Problemi

### Lo schermo non viene trovato
Usa il cavo della scatola: molti cavi ricaricano e basta. Se non cambia, manca il driver **CH340**: scaricalo dalla cartella `CH340` di [github.com/Freenove/Freenove_ESP32_Display](https://github.com/Freenove/Freenove_ESP32_Display), installalo e ricollega lo schermo.

### Il tocco prende il pulsante sbagliato, o l'immagine è capovolta
Dal menu dell'icona usa **Calibra il tocco** o **Gira lo schermo**.

### Un pulsante della guida resta rosso
Apri il Microsoft Store, aggiorna **Programma di installazione app** e riprova.

## Per chi vuole metterci le mani
Il programma del PC è in `pc`, quello dello schermo in `firmware`. A ogni modifica GitHub ricompila `StreamDeck.exe` da solo. I caratteri sono Saira Condensed, licenza SIL OFL.
