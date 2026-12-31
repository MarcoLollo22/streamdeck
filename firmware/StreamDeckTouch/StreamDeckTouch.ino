/*
  Stream deck touch per Freenove ESP32 Display 3.5" (ST7796 + touch XPT2046)

  Sei schermate affiancate, da scorrere con il dito:
    0 stream deck  1 dashboard  2 gioco  3 musica  4 studio  5 stampa 3D
  piu' il salvaschermo. Lo schermo non sa cosa fanno i pulsanti: riceve tutto
  dal PC via USB e rimanda solo quello che tocchi. Solo il timer vive qui.

  PC -> deck (una riga per comando, testo Latin-1; -1 = dato assente)
    STAT cpu tcpu wcpu gpu tgpu wgpu ram ramtot vram vramtot giu su
    TIME <HH:MM> <data>                    orologio
    LIM <gradi>  LUM <10-100>  IDLE <s>    allarme, luminosita', uscita dai pulsanti
    POMO <studio> <pausa> <pausa lunga>    minuti
    QBTN <0-1> <RRGGBB> <icona> <nome>     pulsanti rapidi
    PAGE <nome> / BTN <0-11> <RRGGBB> <icona> <etichetta> / SHOW
    FPS <fps> <media> <minimo> <secondi>   GNAME <gioco>
    MUS <0 niente,1 pausa,2 suona> <posizione> <durata>   MTIT <titolo>  MART <artista>
    ART <0|1>, ARTP <n> <base64>, ARTR <riga> <base64>   copertina 160x160 a 256 colori
    PRN <stato> <%> <minuti> <strato> <strati> <ugello> <piatto>   PNAME <nome>  PEND <HH:MM>
        stato: -1 non collegata, 0 ferma, 1 stampa, 2 pausa, 3 finita, 4 errore
    MET <icona 0-6> <min> <max>  METT <testo>   meteo di domani
    MODE <0-5>  SAVE <0-1>                 cambia schermata, salvaschermo
    HW <0-1>                               0 = niente scorrimento hardware
    PAGES <5-6>                            5 = senza stampa 3D
    GIFT <nome>                            torna al benvenuto con il QR code
    PING / CAL / ROT / INV
  deck -> PC
    READY  PRESS <n>  QPRESS <n>  MEDIA prev|play|next  VIEW <0-5>  TIMER studio|pausa  SVEGLIA

  Il codice e' in deck.h.
*/
#include "deck.h"
