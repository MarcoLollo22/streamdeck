#pragma once
#include <TFT_eSPI.h>
#include <Preferences.h>
#include "fonts.h"

const int W = 480, H = 320, COLS = 4, ROWS = 3, NBTN = COLS * ROWS;
const int TOP = 44, CW = W / COLS, CH = (H - TOP) / ROWS, GAP = 4;
const int BY = 256, BH = 58;                 // barra in basso, uguale in tutte le modalita'
const uint32_t PC_TIMEOUT = 10000;

constexpr uint16_t rgb(uint32_t c) { return ((c >> 8) & 0xF800) | ((c >> 5) & 0x07E0) | ((c >> 3) & 0x1F); }
const uint16_t BG = rgb(0x0E0B0C), PANEL = rgb(0x1E191A), DIM = rgb(0x3A3233), GREY = rgb(0x9C9190),
               IVORY = rgb(0xF7F0E3), CORAL = rgb(0xFF5533), MINT = rgb(0x5FE3CF), GOLD = rgb(0xFFC064),
               VIOLET = rgb(0x8E6BD6);

enum Page { DECK, DASH, GAME, MUSIC, STUDY, PRINT };
int NPAGE = 6;                                // 5 se non c'e' una stampante da seguire
const char *const PAGENAME[] = { "Stream deck", "Dashboard", "Gioco", "Musica", "Studio", "Stampa 3D" };

struct Button { bool used; uint16_t color; char icon[12]; char label[24]; };

TFT_eSPI tft;
TFT_eSprite tile(&tft), band(&tft);
const int TW = 160, TH = 120, BANDW = 32;
Preferences prefs;

// ---------- stato ----------
Button btn[NBTN], quick[2];
char deckName[24] = "", dateText[28] = "", clockText[8] = "--:--";
int clockMin = -1; uint32_t clockAt = 0;
bool hello = false; char friendName[20] = "";  // schermata di benvenuto, finche' non arriva un PC
bool online = false, inv = false, dark = false, saver = false, hw = true;
uint8_t rot = 1, lum = 100;
int limitTemp = 85, idleBack = 0;
uint32_t lastPing = 0, lastTouch = 0, lastReady = 0, sweepAt = 0, now_ = 0;
char line[260], pill[28] = "";
size_t len = 0;

enum { CPU, TCPU, WCPU, GPU, TGPU, WGPU, RAM, RAMT, VRAM, VRAMT, DOWN, UP, NSTAT };
int stat_[NSTAT];
float shown[2] = { 0, 0 }, drawn[2] = { -1, -1 };
const int NH = 93, HSTEP = 5;                // un minuto e mezzo di storia
int8_t hist[2][NH];
int16_t fpsHist[60];
struct { int fps = -1, avg = -1, low = -1, secs = 0; char name[40] = ""; } game;
struct { int state = 0, pos = 0, dur = 0; uint32_t at = 0; char title[80] = "", artist[60] = ""; } music;
const int AW = 160, AX = 12, AY = 66;         // copertina: 256 colori scelti dal PC
struct { bool on = false; int got = 0; uint16_t pal[256]; uint8_t px[AW * AW]; } art;
struct { int state = -1, pct = 0, left = 0, layer = 0, layers = 0, noz = 0, bed = 0; char name[48] = "", end[8] = ""; } job;
struct { int icon = -1, lo = 0, hi = 0; char text[28] = ""; } meteo;
struct { int len[3] = { 25, 5, 15 }; int phase = 0; bool run = false; uint32_t end = 0, left = 25 * 60000UL; int done = 0; uint32_t alert = 0; } pomo;

// ---------- tela: disegna in coordinate di pagina, ritagliando ----------
bool blend = false;                           // true: i bordi si fondono con cio' che c'e' gia' nella tela
struct Cv {
  TFT_eSPI *d; int x0, y0, x1, y1;           // parte di pagina coperta dalla tela
  bool see(int x, int y, int w, int h) const { return x < x1 && y < y1 && x + w > x0 && y + h > y0; }
  void px(int x, int y, uint16_t c) { if (x >= x0 && x < x1 && y >= y0 && y < y1) d->drawPixel(x - x0, y - y0, c); }
  void rect(int x, int y, int w, int h, uint16_t c) {
    int a = max(x, x0), b = max(y, y0), e = min(x + w, x1), f = min(y + h, y1);
    if (e > a && f > b) d->fillRect(a - x0, b - y0, e - a, f - b, c);
  }
  uint16_t under(int x, int y, uint16_t bg) { return blend && x >= x0 && x < x1 && y >= y0 && y < y1 ? ((TFT_eSprite *)d)->readPixel(x - x0, y - y0) : bg; }
};
uint16_t mix(uint16_t a, uint16_t b, float t) {  // t = 0 -> a, t = 1 -> b
  if (t <= 0) return a;
  if (t >= 1) return b;
  int k = t * 256;
  int r = (a >> 11) * (256 - k) + (b >> 11) * k, g = ((a >> 5) & 63) * (256 - k) + ((b >> 5) & 63) * k,
      l = (a & 31) * (256 - k) + (b & 31) * k;
  return (r >> 8) << 11 | (g >> 8) << 5 | (l >> 8);
}
// scorre i pixel visibili di un riquadro e li colora in base alla copertura
template <class F> void cover(Cv &c, float ax, float ay, float bx, float by, uint16_t col, uint16_t bg, F f) {
  int xa = max((int)floorf(ax), c.x0), ya = max((int)floorf(ay), c.y0), xb = min((int)ceilf(bx), c.x1 - 1), yb = min((int)ceilf(by), c.y1 - 1);
  for (int y = ya; y <= yb; y++) for (int x = xa; x <= xb; x++) {
    float a = f(x, y);
    if (a > 0) c.d->drawPixel(x - c.x0, y - c.y0, mix(c.under(x, y, bg), col, a));
  }
}
void disc(Cv &c, float cx, float cy, float r, uint16_t col, uint16_t bg) {
  cover(c, cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1, col, bg, [&](int x, int y) {
    return r + .5f - sqrtf((x - cx) * (x - cx) + (y - cy) * (y - cy)); });
}
void ring(Cv &c, float cx, float cy, float r, float w, uint16_t col, uint16_t bg, int half = 0) {  // half: 1 solo sopra, 2 solo sotto
  cover(c, cx - r - 1, half == 2 ? cy : cy - r - 1, cx + r + 1, half == 1 ? cy : cy + r + 1, col, bg, [&](int x, int y) {
    float d = sqrtf((x - cx) * (x - cx) + (y - cy) * (y - cy));
    return min(r + .5f - d, d - r + w + .5f); });
}
void oval(Cv &c, float cx, float cy, float a, float b, uint16_t col, uint16_t bg) {
  cover(c, cx - a - 1, cy - b - 1, cx + a + 1, cy + b + 1, col, bg, [&](int x, int y) {
    float u = (x - cx) / a, v = (y - cy) / b;
    return 1.4f - fabsf(sqrtf(u * u + v * v) - 1) * a; });
}
void stroke(Cv &c, float x0, float y0, float x1, float y1, float w, uint16_t col, uint16_t bg) {
  float dx = x1 - x0, dy = y1 - y0, l2 = dx * dx + dy * dy, m = w / 2 + 1;
  cover(c, min(x0, x1) - m, min(y0, y1) - m, max(x0, x1) + m, max(y0, y1) + m, col, bg, [&](int x, int y) {
    float t = l2 > 0 ? ((x - x0) * dx + (y - y0) * dy) / l2 : 0;
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    float ex = x - x0 - t * dx, ey = y - y0 - t * dy;
    return w / 2 + .5f - sqrtf(ex * ex + ey * ey); });
}
void tri(Cv &c, float ax, float ay, float bx, float by, float ex, float ey, uint16_t col, uint16_t bg) {
  float s = (bx - ax) * (ey - ay) - (by - ay) * (ex - ax) > 0 ? 1 : -1;
  auto side = [s](float x0, float y0, float x1, float y1, int x, int y) {
    float dx = x1 - x0, dy = y1 - y0;
    return s * (dx * (y - y0) - dy * (x - x0)) / sqrtf(dx * dx + dy * dy); };
  cover(c, min(ax, min(bx, ex)) - 1, min(ay, min(by, ey)) - 1, max(ax, max(bx, ex)) + 1, max(ay, max(by, ey)) + 1, col, bg, [&](int x, int y) {
    return .5f + min(side(ax, ay, bx, by, x, y), min(side(bx, by, ex, ey, x, y), side(ex, ey, ax, ay, x, y))); });
}
void box(Cv &c, int x, int y, int w, int h, int r, uint16_t col, uint16_t bg) {
  if (!c.see(x, y, w, h)) return;
  c.rect(x, y + r, w, h - 2 * r, col);
  c.rect(x + r, y, w - 2 * r, r, col);
  c.rect(x + r, y + h - r, w - 2 * r, r, col);
  for (int j = 0; j < r; j++) for (int i = 0; i < r; i++) {
    float a = r + .5f - sqrtf((r - i - .5f) * (r - i - .5f) + (r - j - .5f) * (r - j - .5f));
    if (a <= 0) continue;
    int xs[2] = { x + i, x + w - 1 - i }, ys[2] = { y + j, y + h - 1 - j };
    for (int X : xs) for (int Y : ys) c.px(X, Y, mix(c.under(X, Y, bg), col, a));
  }
}

// ---------- testo ----------
const Glyph *glyph(const Font &f, uint8_t ch) {
  if (f.n > 95 && ch >= 32 && ch < 127) return &f.g[ch - 32];
  for (int i = f.n > 95 ? 95 : 0; i < f.n; i++) if (f.g[i].code == ch) return &f.g[i];
  return nullptr;
}
int textW(const Font &f, const char *s) {
  int w = 0;
  for (; *s; s++) if (auto g = glyph(f, *s)) w += g->adv;
  return w;
}
enum { LEFT, CENTER, RIGHT };
// y e' la linea di base; bg serve a sfumare i bordi
void text(Cv &c, const Font &f, int x, int y, const char *s, uint16_t col, uint16_t bg, int align = LEFT) {
  if (y - 90 > c.y1 || y + 30 < c.y0) return;
  if (align != LEFT) x -= align == CENTER ? textW(f, s) / 2 : textW(f, s);
  for (; *s; s++) {
    auto g = glyph(f, *s);
    if (!g) continue;
    if (c.see(x + g->xo, y + g->yo, g->w, g->h)) {
      const uint8_t *p = f.bits + g->off;
      for (int i = 0; i < g->w * g->h; i++) {
        int a = i & 1 ? p[i >> 1] & 15 : p[i >> 1] >> 4;
        int X = x + g->xo + i % g->w, Y = y + g->yo + i / g->w;
        if (a) c.px(X, Y, a == 15 ? col : mix(c.under(X, Y, bg), col, a / 15.0f));
      }
    }
    x += g->adv;
  }
}
// taglia con i puntini cio' che non entra; restituisce quanti caratteri ha usato
int fit(const Font &f, const char *s, int w, char *out, size_t n, bool words = false) {
  if (textW(f, s) <= w) { strlcpy(out, s, n); return strlen(s); }
  int used = 0, sum = words ? 0 : textW(f, "..."), space = 0;
  for (; s[used] && used < (int)n - 4; used++) {
    auto g = glyph(f, s[used]);
    sum += g ? g->adv : 0;
    if (sum > w) break;
    if (s[used] == ' ') space = used;
  }
  if (words && space) used = space;
  memmove(out, s, used); strcpy(out + used, words ? "" : "...");
  return used;
}
void textFit(Cv &c, const Font &f, int x, int y, int w, const char *s, uint16_t col, uint16_t bg, int align = LEFT) {
  char b[80]; fit(f, s, w, b, sizeof b); text(c, f, x, y, b, col, bg, align);
}

// ---------- icone, attorno a (x, y) in circa 40x36 pixel ----------
void speaker(Cv &c, int x, int y, uint16_t k, uint16_t b) {
  c.rect(x - 17, y - 6, 8, 12, k); tri(c, x - 13, y, x + 1, y - 14, x + 1, y + 14, k, b);
}
void icon(Cv &c, const char *n, int x, int y, uint16_t k, uint16_t b) {
  if (!c.see(x - 26, y - 24, 52, 48)) return;
  auto is = [&](const char *s) { return !strcmp(n, s); };
  if (is("play")) { tri(c, x - 17, y - 13, x + 3, y, x - 17, y + 13, k, b); c.rect(x + 6, y - 13, 5, 27, k); c.rect(x + 14, y - 13, 5, 27, k); }
  else if (is("start")) tri(c, x - 10, y - 16, x + 16, y, x - 10, y + 16, k, b);
  else if (is("pause")) { box(c, x - 12, y - 15, 9, 30, 2, k, b); box(c, x + 3, y - 15, 9, 30, 2, k, b); }
  else if (is("next")) { tri(c, x - 16, y - 12, x, y, x - 16, y + 12, k, b); tri(c, x - 1, y - 12, x + 13, y, x - 1, y + 12, k, b); c.rect(x + 13, y - 12, 4, 25, k); }
  else if (is("prev")) { tri(c, x + 16, y - 12, x, y, x + 16, y + 12, k, b); tri(c, x + 1, y - 12, x - 13, y, x + 1, y + 12, k, b); c.rect(x - 17, y - 12, 4, 25, k); }
  else if (is("volup")) { speaker(c, x, y, k, b); c.rect(x + 6, y - 2, 14, 4, k); c.rect(x + 11, y - 7, 4, 14, k); }
  else if (is("voldown")) { speaker(c, x, y, k, b); c.rect(x + 6, y - 2, 14, 4, k); }
  else if (is("mute")) { speaker(c, x, y, k, b); stroke(c, x + 7, y - 6, x + 19, y + 6, 3, k, b); stroke(c, x + 19, y - 6, x + 7, y + 6, 3, k, b); }
  else if (is("mic")) { box(c, x - 6, y - 18, 12, 23, 6, k, b); ring(c, x, y - 2, 13, 3, k, b, 2); c.rect(x - 1, y + 10, 3, 6, k); c.rect(x - 8, y + 15, 17, 3, k); }
  else if (is("game")) { box(c, x - 22, y - 11, 44, 24, 11, k, b); c.rect(x - 15, y - 1, 11, 3, b); c.rect(x - 11, y - 5, 3, 11, b); disc(c, x + 8, y + 3, 3, b, k); disc(c, x + 14, y - 3, 3, b, k); }
  else if (is("chat")) { box(c, x - 20, y - 15, 40, 26, 8, k, b); tri(c, x - 12, y + 9, x - 1, y + 10, x - 12, y + 19, k, b); for (int i = -1; i <= 1; i++) disc(c, x + i * 10, y - 2, 2.6f, b, k); }
  else if (is("web")) { disc(c, x, y, 17, k, b); disc(c, x, y, 14, b, k); oval(c, x, y, 7, 15, k, b); c.rect(x - 15, y - 1, 31, 2, k); }
  else if (is("music")) { disc(c, x - 9, y + 11, 6, k, b); disc(c, x + 11, y + 7, 6, k, b); c.rect(x - 6, y - 12, 3, 23, k); c.rect(x + 14, y - 16, 3, 23, k); tri(c, x - 6, y - 13, x + 17, y - 18, x + 17, y - 10, k, b); tri(c, x - 6, y - 13, x + 17, y - 11, x - 6, y - 5, k, b); }
  else if (is("folder")) { box(c, x - 20, y - 15, 18, 12, 3, k, b); box(c, x - 20, y - 10, 40, 26, 3, k, b); }
  else if (is("back")) { tri(c, x - 20, y, x - 4, y - 14, x - 4, y + 14, k, b); c.rect(x - 5, y - 5, 24, 10, k); }
  else if (is("camera")) { box(c, x - 20, y - 10, 40, 26, 4, k, b); c.rect(x - 8, y - 15, 16, 7, k); disc(c, x, y + 3, 9, b, k); disc(c, x, y + 3, 5, k, b); }
  else if (is("rec")) { disc(c, x, y, 17, k, b); disc(c, x, y, 13, b, k); disc(c, x, y, 9, k, b); }
  else if (is("lock")) { ring(c, x, y - 4, 11, 4, k, b, 1); box(c, x - 14, y - 4, 28, 21, 4, k, b); disc(c, x, y + 4, 3, b, k); c.rect(x - 1, y + 5, 3, 7, b); }
  else if (is("chart")) { c.rect(x - 17, y + 2, 8, 13, k); c.rect(x - 4, y - 14, 8, 29, k); c.rect(x + 9, y - 6, 8, 21, k); }
  else if (is("code")) { stroke(c, x - 9, y - 11, x - 20, y, 3.4f, k, b); stroke(c, x - 20, y, x - 9, y + 11, 3.4f, k, b); stroke(c, x + 9, y - 11, x + 20, y, 3.4f, k, b); stroke(c, x + 20, y, x + 9, y + 11, 3.4f, k, b); stroke(c, x + 4, y - 15, x - 4, y + 15, 3.4f, k, b); }
  else if (is("screen")) { box(c, x - 21, y - 15, 42, 27, 4, k, b); box(c, x - 17, y - 11, 34, 19, 2, b, k); c.rect(x - 3, y + 11, 6, 5, k); c.rect(x - 11, y + 15, 22, 3, k); }
  else if (is("save")) { box(c, x - 16, y - 16, 32, 32, 4, k, b); c.rect(x - 9, y - 16, 18, 11, b); c.rect(x + 2, y - 14, 4, 7, k); box(c, x - 10, y + 1, 20, 15, 2, b, k); }
  else if (is("reset")) { ring(c, x, y, 15, 4, k, b); c.rect(x + 3, y - 17, 14, 12, b); tri(c, x + 2, y - 20, x + 14, y - 12, x + 2, y - 4, k, b); }
  else if (is("grid")) for (int i = 0; i < 6; i++) box(c, x - 19 + i % 3 * 14, y - 12 + i / 3 * 14, 10, 10, 2, k, b);
  else disc(c, x, y, 9, k, b);
}
void sky(Cv &c, int n, int x, int y) {        // 0 sole 1 poco nuvoloso 2 nuvoloso 3 nebbia 4 pioggia 5 neve 6 temporale
  if (!c.see(x - 34, y - 34, 68, 68)) return;
  if (n < 2) {
    int sx = n ? x + 12 : x, sy = n ? y - 10 : y, r = n ? 10 : 13;
    for (int i = 0; i < 8; i++) { float a = i * PI / 4; stroke(c, sx + cosf(a) * (r + 5), sy + sinf(a) * (r + 5), sx + cosf(a) * (r + 11), sy + sinf(a) * (r + 11), 3, GOLD, BG); }
    disc(c, sx, sy, r, GOLD, BG);
  }
  if (n) {
    uint16_t k = n == 1 || blend ? IVORY : GREY; int cy = n > 2 ? y - 6 : y + 4;
    cover(c, x - 25, cy - 18, x + 27, cy + 16, k, BG, [&](int px, int py) {   // unione di tre cerchi e una base
      auto d = [&](float ox, float oy, float r) { return r + .5f - sqrtf((px - x - ox) * (px - x - ox) + (py - cy - oy) * (py - cy - oy)); };
      float base = px >= x - 13 && px <= x + 14 && py >= cy + 2 && py <= cy + 14 ? 1 : 0;
      return max(base, max(d(-13, 4, 10), max(d(0, -4, 13), d(14, 3, 11)))); });
    if (n == 3) for (int i = 0; i < 2; i++) box(c, x - 20 + i * 6, y + 14 + i * 7, 36, 3, 1, k, BG);
    if (n == 4) for (int i = -1; i < 2; i++) stroke(c, x + i * 12 + 2, y + 15, x + i * 12 - 3, y + 26, 3, blend ? IVORY : MINT, BG);
    if (n == 5) for (int i = -1; i < 2; i++) disc(c, x + i * 12, y + 19 + (i ? 0 : 6), 2.6f, IVORY, BG);
    if (n == 6) { tri(c, x + 3, y + 7, x - 8, y + 21, x + 1, y + 20, GOLD, BG); tri(c, x - 2, y + 30, x + 9, y + 16, x, y + 17, GOLD, BG); }
  }
}

// ---------- zone sensibili ----------
struct Zone { int id, x, y, w, h; };
enum { ZDECK = 100, ZQ0, ZQ1, ZBACK, ZPREV, ZPLAY, ZNEXT, ZSTART, ZSKIP, NOZONE = -1 };
int pressed = NOZONE, lastMode = DASH;
const int CX = 206, CWID = 266;               // spazio a destra del tasto Stream deck
Zone slot(int id, int i, int n) { int w = (CWID - (n - 1) * 8) / n; return { id, CX + i * (w + 8), BY, w, BH }; }
int zones(int p, Zone *z) {
  int n = 0;
  if (saver) return 0;                        // un tocco qualunque lo chiude
  if (p == DECK) {
    z[n++] = { ZBACK, 0, 0, 170, TOP };
    for (int i = 0; i < NBTN; i++) if (btn[i].used) z[n++] = { i, i % COLS * CW + GAP, TOP + i / COLS * CH + GAP, CW - 2 * GAP, CH - 2 * GAP };
    return n;
  }
  z[n++] = { ZDECK, 8, BY, 190, BH };
  if (p == DASH || p == GAME) for (int i = 0; i < 2; i++) if (quick[i].used) z[n++] = slot(ZQ0 + i, i, 2);
  if (p == MUSIC) for (int i = 0; i < 3; i++) z[n++] = slot(ZPREV + i, i, 3);
  if (p == STUDY) for (int i = 0; i < 2; i++) z[n++] = slot(ZSTART + i, i, 2);
  return n;
}

// ---------- pezzi comuni ----------
bool hot() { return online && (stat_[TCPU] >= limitTemp || stat_[TGPU] >= limitTemp); }
uint16_t tempColor(int t) { return t < 0 ? GREY : t < limitTemp - 25 ? IVORY : mix(GOLD, CORAL, (t - limitTemp + 25) / 25.0f); }
void degText(char *b, int t) { if (t < 0) strcpy(b, "--\xB0"); else sprintf(b, "%d\xB0", t); }
void howLong(char *b, size_t n, int min_) {
  if (min_ < 60) snprintf(b, n, "%d min", min_); else snprintf(b, n, "%d h %d min", min_ / 60, min_ % 60);
}
uint32_t pomoLeft() { return pomo.run ? (int32_t)(pomo.end - now_) > 0 ? pomo.end - now_ : 0 : pomo.left; }
void mmss(char *b, uint32_t s) { sprintf(b, "%d:%02d", (int)(s / 60), (int)(s % 60)); }
void makePill(char *b, size_t n) {
  *b = 0;
  char t[12];
  if (pomo.alert) strlcpy(b, pomo.phase ? "Pausa!" : "Si riparte", n);
  else if (!online) strlcpy(b, "In attesa del PC", n);
  else if (hot()) { bool c = stat_[TCPU] >= limitTemp; snprintf(b, n, "%s a %d\xB0", c ? "CPU" : "GPU", stat_[c ? TCPU : TGPU]); }
  else if (pomo.run) { mmss(t, (pomoLeft() + 999) / 1000); snprintf(b, n, "%s %s", pomo.phase ? "Pausa" : "Studio", t); }
  else if (job.state == 1) snprintf(b, n, "Stampa %d%%", job.pct);
  else if (job.state == 3) strlcpy(b, "Stampa finita", n);
  else if (stat_[WCPU] >= 0 || stat_[WGPU] >= 0) snprintf(b, n, "%d W", max(0, stat_[WCPU]) + max(0, stat_[WGPU]));
}
void header(Cv &c, int p) {
  if (!c.see(0, 0, W, 40)) return;
  if (p == DECK) {
    uint16_t k = pressed == ZBACK ? IVORY : CORAL;
    stroke(c, 22, 14, 14, 22, 3, k, BG); stroke(c, 14, 22, 22, 30, 3, k, BG);
    text(c, F20, 34, 29, PAGENAME[lastMode], IVORY, BG);
  } else {
    text(c, F28, 12, 29, clockText, IVORY, BG);
    int x = 24 + textW(F28, clockText);
    textFit(c, F20, x, 28, 198 - x, p == DASH ? dateText : PAGENAME[p], GREY, BG);
  }
  int y = p == DECK ? 22 : 18;
  for (int i = 0, x = 203; i < NPAGE; i++) { int w = i == p ? 18 : 7; box(c, x, y - 3, w, 7, 3, i == p ? CORAL : DIM, BG); x += w + 6; }
  bool alarm = hot() || pomo.alert;
  const char *t = p == DECK && !alarm && online && !pomo.run ? deckName : pill;
  if (!*t) return;
  if (t == deckName) { text(c, F20, 468, 29, t, GREY, BG, RIGHT); return; }
  int w = textW(F20, t) + 20;
  box(c, 472 - w, y - 13, w, 27, 8, alarm ? CORAL : PANEL, BG);
  text(c, F20, 482 - w, y + 8, t, alarm ? BG : IVORY, alarm ? CORAL : PANEL);
}
void key(Cv &c, const Zone &z, const char *ic, uint16_t col, uint16_t ink = IVORY) {
  if (!c.see(z.x, z.y, z.w, z.h)) return;
  bool on = pressed == z.id;
  box(c, z.x, z.y, z.w, z.h, 12, on ? IVORY : col, BG);
  icon(c, ic, z.x + z.w / 2, z.y + z.h / 2, on ? BG : ink, on ? IVORY : col);
}
void deckKey(Cv &c, uint16_t col = CORAL, uint16_t ink = BG) {   // sempre nello stesso punto
  if (!c.see(8, BY, 190, BH)) return;
  if (pressed == ZDECK) { col = IVORY; ink = BG; }
  box(c, 8, BY, 190, BH, 12, col, BG);
  icon(c, "grid", 40, BY + 29, ink, col);
  text(c, F20, 72, BY + 36, "Stream deck", ink, col);
}
void meter(Cv &c, int x, int y, int n, float p, uint16_t col) {  // barra a tacche
  for (int i = 0; i < n; i++) box(c, x + i * 6, y, 4, 10, 1, i < p * n ? (i > n * .87f ? CORAL : col) : DIM, BG);
}

// ---------- dashboard ----------
const int NTICK = 45;
void gauge(Cv &c, int k) {
  const int cx = 83 + k * 152, cy = 116;
  if (!c.see(cx - 75, cy - 80, 150, 150)) return;
  float v = shown[k];
  int load = stat_[k ? GPU : CPU], temp = stat_[k ? TGPU : TCPU];
  bool blink = online && temp >= limitTemp && (now_ / 400) % 2;
  char b[12];
  for (int i = 0; i < NTICK; i++) {
    float p = i / (NTICK - 1.0f), a = (135 + 270 * p) * DEG_TO_RAD, ca = cosf(a), sa = sinf(a);
    float in = i % 11 == 0 ? 52 : 56, lit = v / 100 * (NTICK - 1) - i + 1;
    if (v < .5f) lit = 0;
    bool red = p >= .88f;
    uint16_t on = red ? CORAL : k ? mix(IVORY, MINT, p * 1.6f) : mix(IVORY, GOLD, p * 1.6f), off = red ? mix(BG, CORAL, .35f) : DIM;
    stroke(c, cx + ca * in, cy + sa * in, cx + ca * 70, cy + sa * 70, 3.4f, mix(off, on, lit), BG);
  }
  text(c, F20, cx, 88, k ? "GPU" : "CPU", k ? MINT : GOLD, BG, CENTER);
  if (load < 0 && !sweepAt) strcpy(b, "--"); else sprintf(b, "%d", (int)(v + .5f));
  int w = textW(F52, b);
  text(c, F52, cx - 5, 133, b, IVORY, BG, CENTER);
  text(c, F20, cx - 3 + w / 2, 133, "%", GREY, BG);
  degText(b, temp);
  if (blink) box(c, cx - 32, 149, 64, 32, 8, CORAL, BG);
  text(c, F28, cx + 3, 176, b, blink ? BG : tempColor(temp), blink ? CORAL : BG, CENTER);
}
void chartBack(Cv &c, int x, int y, int w, int h) {
  c.rect(x, y, w, h, PANEL);
  for (int j = 14; j < h; j += 15) for (int i = 2; i < w; i += 8) c.px(x + i, y + j, DIM);
}
void curve(Cv &c, int x, float y0, float y1, int step, int bottom, uint16_t col, bool fill) {
  if (!c.see(x - 2, 0, step + 4, H)) return;
  if (fill) for (int i = 0; i < step; i++) {
    int t = y0 + (y1 - y0) * i / step;
    for (int y = t; y < bottom; y++) c.px(x + i, y, mix(PANEL, col, .42f * (bottom - y) / (bottom - t + 1)));
  }
  stroke(c, x, y0, x + step, y1, 2.2f, col, PANEL);
}
void speed(char *b, size_t n, int kb) {
  if (kb < 0) strlcpy(b, "--", n);
  else if (kb < 1000) snprintf(b, n, "%d K", kb);
  else snprintf(b, n, kb < 100000 ? "%.1f M" : "%.0f M", kb / 1000.0);
}
void pageDash(Cv &c) {
  char a[16], b[16];
  gauge(c, 0); gauge(c, 1);
  if (c.see(318, 40, 160, 146)) {
    for (int r = 0; r < 2; r++) {
      int y = 40 + r * 48, u = stat_[r ? VRAM : RAM], t = stat_[r ? VRAMT : RAMT];
      text(c, F20, 322, y + 22, r ? "VRAM" : "RAM", GREY, BG);
      if (u < 0 || t <= 0) text(c, F20, 472, y + 22, "--", IVORY, BG, RIGHT);
      else {
        snprintf(a, sizeof a, "%d.%d", u / 10, u % 10); snprintf(b, sizeof b, " / %d GB", (t + 5) / 10);
        text(c, F15, 472, y + 22, b, GREY, BG, RIGHT);
        text(c, F20, 472 - textW(F15, b), y + 22, a, IVORY, BG, RIGHT);
      }
      meter(c, 322, y + 31, 25, u < 0 || t <= 0 ? 0 : min(1.0f, u / (float)t), r ? MINT : GOLD);
    }
    speed(a, sizeof a, stat_[DOWN]); speed(b, sizeof b, stat_[UP]);
    text(c, F20, 322, 168, "RETE", GREY, BG);
    tri(c, 378, 148, 388, 148, 383, 156, MINT, BG); text(c, F20, 472, 157, a, IVORY, BG, RIGHT);
    tri(c, 378, 176, 388, 176, 383, 168, GOLD, BG); text(c, F20, 472, 178, b, IVORY, BG, RIGHT);
  }
  if (c.see(8, 190, 464, 58)) {
    chartBack(c, 8, 190, 464, 58);
    for (int k = 0; k < 2; k++) for (int i = 0; i < NH - 1; i++)
      if (hist[k][i] >= 0 && hist[k][i + 1] >= 0) curve(c, 8 + i * HSTEP, 243 - hist[k][i] * .48f, 243 - hist[k][i + 1] * .48f, HSTEP, 248, k ? MINT : GOLD, !k);
  }
}
void quickKeys(Cv &c) { for (int i = 0; i < 2; i++) if (quick[i].used) key(c, slot(ZQ0 + i, i, 2), quick[i].icon, quick[i].color); }

// ---------- gioco ----------
void pageGame(Cv &c) {
  char b[40];
  bool on = *game.name;
  textFit(c, F26, 12, 72, 296, on ? game.name : "Nessun gioco aperto", on ? IVORY : GREY, BG);
  if (game.fps < 0) strcpy(b, "--"); else sprintf(b, "%d", game.fps);
  text(c, F92, 8, 154, b, game.fps >= 0 && game.fps < 30 ? CORAL : IVORY, BG);
  int x = 18 + textW(F92, b);
  text(c, F26, x, 154, "FPS", MINT, BG);
  if (game.avg >= 0) {
    sprintf(b, "media %d", game.avg); text(c, F20, x, 104, b, GREY, BG);
    sprintf(b, "minimo %d", game.low); text(c, F20, x, 126, b, GREY, BG);
  }
  if (c.see(8, 176, 300, 72)) {
    int top = 60;
    for (int v : fpsHist) top = max(top, (int)v);
    chartBack(c, 8, 176, 300, 72);
    for (int i = 0; i < 59; i++) if (fpsHist[i] >= 0 && fpsHist[i + 1] >= 0)
      curve(c, 8 + i * 5, 244 - fpsHist[i] * 62.0f / top, 244 - fpsHist[i + 1] * 62.0f / top, 5, 248, MINT, true);
  }
  if (!c.see(318, 40, 162, 212)) return;
  if (on) { howLong(b, sizeof b, game.secs / 60); text(c, F20, 472, 70, b, GREY, BG, RIGHT); }
  for (int k = 0; k < 2; k++) {
    int y = 92 + k * 80, load = stat_[k ? GPU : CPU];
    text(c, F20, 322, y + 22, k ? "GPU" : "CPU", k ? MINT : GOLD, BG);
    if (load < 0) strcpy(b, "--%"); else sprintf(b, "%d%%", load);
    text(c, F20, 368, y + 22, b, IVORY, BG);
    degText(b, stat_[k ? TGPU : TCPU]); text(c, F28, 474, y + 24, b, tempColor(stat_[k ? TGPU : TCPU]), BG, RIGHT);
    meter(c, 322, y + 36, 25, max(0, load) / 100.0f, k ? MINT : GOLD);
    int w = stat_[k ? WGPU : WCPU];
    if (w >= 0) { sprintf(b, "%d W", w); text(c, F15, 472, y + 66, b, GREY, BG, RIGHT); }
  }
}

// ---------- musica ----------
int musicPos() { int p = music.pos + (music.state == 2 ? (now_ - music.at) / 1000 : 0); return music.dur > 0 ? min(p, music.dur) : p; }
void pageMusic(Cv &c) {
  const int vx = 92, vy = 146;
  bool any = music.state > 0;
  unsigned hash = 7;
  for (const char *p = music.title; *p; p++) hash = hash * 31 + (uint8_t)*p;
  const uint16_t pal[4] = { CORAL, GOLD, MINT, VIOLET };
  uint16_t lab = any ? pal[hash % 4] : DIM;
  if (art.on && any && c.see(AX, AY, AW, AW)) {
    const int R = 8;                          // si scopre dall'alto mentre arriva
    for (int y = max(c.y0, AY); y < min(c.y1, AY + AW); y++) for (int x = max(c.x0, AX); x < min(c.x1, AX + AW); x++) {
      int i = x - AX, j = y - AY; uint16_t k = j < art.got ? art.pal[art.px[j * AW + i]] : rgb(0x241E1F);
      float ex = i < R ? R - i - .5f : i >= AW - R ? i - AW + R + .5f : 0, ey = j < R ? R - j - .5f : j >= AW - R ? j - AW + R + .5f : 0;
      if (ex > 0 && ey > 0) { float d = R - sqrtf(ex * ex + ey * ey) + .5f; if (d <= 0) continue; if (d < 1) k = mix(BG, k, d); }
      c.px(x, y, k);
    }
  }
  if (!(art.on && any) && c.see(vx - 88, vy - 92, 190, 184)) {
    // vinile: solchi e due riflessi fermi, etichetta che gira
    for (int y = max(c.y0, vy - 84); y < min(c.y1, vy + 85); y++) for (int x = max(c.x0, vx - 84); x < min(c.x1, vx + 85); x++) {
      float dx = x - vx, dy = y - vy, r = sqrtf(dx * dx + dy * dy);
      if (r > 84.5f || r < 26) continue;
      float s = fabsf(dx * .5f + dy * .866f) / r, shine = s > .93f ? (s - .93f) * 4 : 0;
      uint16_t k = mix(((int)r % 5) ? rgb(0x1B1718) : rgb(0x2C2627), IVORY, shine);
      c.px(x, y, r > 83.5f ? mix(k, BG, r - 83.5f) : k);
    }
    disc(c, vx, vy, 28, lab, rgb(0x1B1718));
    float a = music.state == 2 ? now_ * .0035f : .6f;
    for (int i = 0; i < 3; i++) { float t = a + i * 2.094f; stroke(c, vx + cosf(t) * 12, vy + sinf(t) * 12, vx + cosf(t) * 22, vy + sinf(t) * 22, 4, BG, lab); }
    disc(c, vx, vy, 4, BG, lab);
    float ex = music.state == 2 ? 142 : 172, ey = music.state == 2 ? 112 : 128;   // braccio sul disco solo se suona
    disc(c, 176, 66, 8, GREY, BG); stroke(c, 176, 66, ex + 6, ey - 18, 4, GREY, BG); stroke(c, ex + 6, ey - 18, ex - 4, ey, 7, IVORY, BG);
  }
  if (!c.see(200, 40, 280, 212)) return;
  if (!any) { text(c, F26, 204, 132, "Nessun brano", IVORY, BG); text(c, F20, 204, 160, "Avvia la musica sul PC", GREY, BG); return; }
  text(c, F15, 204, 66, music.state == 2 ? "In ascolto" : "In pausa", GREY, BG);
  char b[80];
  int n = fit(F26, music.title, 266, b, sizeof b, true), y = 98;
  text(c, F26, 204, y, b, IVORY, BG);
  if (music.title[n]) { while (music.title[n] == ' ') n++; textFit(c, F26, 204, y += 30, 266, music.title + n, IVORY, BG); }
  textFit(c, F20, 204, y + 28, 266, music.artist, lab, BG);
  int p = musicPos();
  float q = music.dur > 0 ? p / (float)music.dur : 0;
  for (int i = 0; i < 44; i++) box(c, 204 + i * 6, 190, 4, i == (int)(q * 43.99f) ? 20 : 12, 1, i <= q * 43.99f ? lab : DIM, BG);
  mmss(b, p); text(c, F20, 204, 238, b, IVORY, BG);
  if (music.dur > 0) { mmss(b, music.dur); text(c, F20, 466, 238, b, GREY, BG, RIGHT); }
}

// ---------- studio ----------
int pomoTotal() { return pomo.phase == 0 ? pomo.len[0] : pomo.done && pomo.done % 4 == 0 ? pomo.len[2] : pomo.len[1]; }
void pageStudy(Cv &c) {
  const int cx = 112, cy = 146;
  uint32_t s = (pomoLeft() + 999) / 1000;
  uint16_t k = pomo.phase ? MINT : GOLD;
  bool flash = pomo.alert && (now_ / 350) % 2;
  char b[40];
  if (c.see(cx - 100, cy - 100, 200, 200)) {
    float p = s / (pomoTotal() * 60.0f) * 60;
    for (int i = 0; i < 60; i++) {
      float a = (i * 6 - 90) * DEG_TO_RAD, ca = cosf(a), sa = sinf(a), lit = p - i;
      float in = i % 5 ? 82 : 76;
      stroke(c, cx + ca * in, cy + sa * in, cx + ca * 96, cy + sa * 96, 4, flash ? CORAL : mix(DIM, k, lit), BG);
    }
    mmss(b, s);
    text(c, F52, cx, cy + 20, b, flash ? CORAL : IVORY, BG, CENTER);
    text(c, F20, cx, cy - 36, pomo.phase ? "Pausa" : "Studio", k, BG, CENTER);
    text(c, F15, cx, cy + 50, pomo.run ? "" : pomoLeft() == pomoTotal() * 60000UL ? "pronto" : "fermo", GREY, BG, CENTER);
  }
  if (!c.see(230, 40, 250, 212)) return;
  text(c, F26, 236, 84, pomo.phase ? "Stacca un attimo" : pomo.run ? "Concentrati" : "Quando vuoi", IVORY, BG);
  int nextLen = pomo.phase ? pomo.len[0] : (pomo.done + 1) % 4 == 0 ? pomo.len[2] : pomo.len[1];
  sprintf(b, pomo.phase ? "Poi %d min di studio" : "Poi %d min di pausa", nextLen);
  text(c, F20, 236, 112, b, GREY, BG);
  text(c, F20, 236, 164, "Oggi", GREY, BG);
  howLong(b, sizeof b, pomo.done * pomo.len[0]); text(c, F26, 282, 164, b, IVORY, BG);
  for (int i = 0; i < 8; i++) box(c, 236 + i * 29, 182, 23, 23, 6, i < pomo.done ? GOLD : i == pomo.done && !pomo.phase && pomo.run ? mix(BG, GOLD, .4f) : DIM, BG);
  sprintf(b, pomo.done == 1 ? "%d sessione finita" : "%d sessioni finite", pomo.done); text(c, F15, 236, 230, b, GREY, BG);
}

// ---------- stampa 3D ----------
void pagePrint(Cv &c) {
  const int px = 108, base = 228, N = 24;
  bool active = job.state == 1 || job.state == 2, known = job.state > 0;
  int pct = job.state == 3 ? 100 : active || job.state == 4 ? job.pct : 0;
  if (c.see(8, 40, 200, 212)) {
    float row = pct * N / 100.0f;
    for (int i = 0; i < N; i++) {            // un vaso che cresce strato per strato
      float hw_ = 40 + 20 * sinf(i * .27f + .5f);
      box(c, px - hw_, base - 6 - i * 6, hw_ * 2, 5, 2, i < row ? job.state == 4 ? GREY : mix(CORAL, GOLD, i / (float)N) : PANEL, BG);
    }
    box(c, 16, base, 184, 6, 3, GREY, BG);
    if (active) {
      int i = min(N - 1, (int)row); float hw_ = 32 + 18 * sinf(i * .27f + .5f);
      int nx = px + (job.state == 1 ? sinf(now_ * .004f) * hw_ : 0), ny = base - 7 - i * 6;
      box(c, nx - 11, ny - 34, 22, 22, 4, IVORY, BG); tri(c, nx - 8, ny - 13, nx + 8, ny - 13, nx, ny, IVORY, BG);
    }
  }
  if (!c.see(212, 40, 268, 212)) return;
  char b[40];
  if (!known) {
    text(c, F26, 220, 120, job.state < 0 ? online ? "Stampante non collegata" : "In attesa del PC" : "Nessuna stampa", IVORY, BG);
    text(c, F20, 220, 148, job.state < 0 ? online ? "Impostala in config.json" : "I dati arrivano da l\xEC" : "La A1 mini \xE8 libera", GREY, BG);
    return;
  }
  textFit(c, F26, 220, 72, 250, *job.name ? job.name : "Stampa", IVORY, BG);
  sprintf(b, "%d", pct); text(c, F92, 216, 154, b, IVORY, BG);
  text(c, F26, 224 + textW(F92, b), 154, "%", GREY, BG);
  if (job.state == 1) { char t[20]; howLong(t, sizeof t, job.left); snprintf(b, sizeof b, "%s rimasti", t); }
  else strcpy(b, job.state == 2 ? "In pausa" : job.state == 3 ? "Finita, vieni a prenderla" : "Si \xE8 fermata");
  text(c, F20, 220, 188, b, job.state == 4 ? CORAL : job.state == 3 ? MINT : GOLD, BG);
  if (active && job.layers > 0) { sprintf(b, "Strato %d di %d", job.layer, job.layers); text(c, F20, 220, 212, b, GREY, BG); }
  snprintf(b, sizeof b, "Ugello %d\xB0  Piatto %d\xB0", job.noz, job.bed); text(c, F20, 220, 236, b, GREY, BG);
}

// ---------- pulsanti ----------
void pageDeck(Cv &c) {
  for (int i = 0; i < NBTN; i++) {
    int x = i % COLS * CW + GAP, y = TOP + i / COLS * CH + GAP, w = CW - 2 * GAP, h = CH - 2 * GAP;
    if (!c.see(x, y, w, h)) continue;
    if (!btn[i].used) { box(c, x, y, w, h, 12, PANEL, BG); box(c, x + 2, y + 2, w - 4, h - 4, 10, BG, PANEL); continue; }
    uint16_t col = btn[i].color, fill = pressed == i ? IVORY : col;
    int lumi = ((col >> 11) * 8 * 299 + ((col >> 5) & 63) * 4 * 587 + (col & 31) * 8 * 114) / 1000;
    uint16_t ink = pressed == i || lumi > 140 ? BG : IVORY;
    box(c, x, y, w, h, 12, fill, BG);
    icon(c, btn[i].icon, x + w / 2, y + 31, ink, fill);
    const Font &f = textW(F20, btn[i].label) <= w - 8 ? F20 : F15;
    text(c, f, x + w / 2, y + h - 11, btn[i].label, ink, fill, CENTER);
  }
}

// ---------- salvaschermo: un treno attraversa un paesaggio che segue l'ora ----------
const int HOR = 200;                          // sotto si muove tutto, sopra solo nuvole e stelle
float landT = 0, skyT = 0;                    // secondi, aggiornati dal ciclo principale
struct Look { int at; uint32_t top, low, far_, mid, near_; };   // minuto del giorno e colori
const Look LOOKS[] = {
  { 0,    0x0A0F2A, 0x33285F, 0x2A2450, 0x1A1736, 0x0C0B1A },
  { 330,  0x0A0F2A, 0x33285F, 0x2A2450, 0x1A1736, 0x0C0B1A },
  { 430,  0x363C70, 0xF5A27C, 0x8F5C7C, 0x503B5E, 0x231B30 },
  { 540,  0x1D6A8C, 0x9FD0C4, 0x5A9A9C, 0x2E6D66, 0x173F3C },
  { 960,  0x1D6A8C, 0x9FD0C4, 0x5A9A9C, 0x2E6D66, 0x173F3C },
  { 1080, 0x3A295E, 0xFF7C48, 0x9C4662, 0x572B4B, 0x24142B },
  { 1200, 0x0A0F2A, 0x33285F, 0x2A2450, 0x1A1736, 0x0C0B1A },
  { 1440, 0x0A0F2A, 0x33285F, 0x2A2450, 0x1A1736, 0x0C0B1A } };
uint32_t mix24(uint32_t a, uint32_t b, int k) {  // k da 0 a 256
  uint32_t o = 0;
  for (int sh = 0; sh < 24; sh += 8) o |= ((((a >> sh) & 255) * (256 - k) + ((b >> sh) & 255) * k) >> 8) << sh;
  return o;
}
Look lookAt(int m) {
  int i = 0;
  while (LOOKS[i + 1].at < m) i++;
  const Look &a = LOOKS[i], &b = LOOKS[i + 1]; int k = (m - a.at) * 256 / (b.at - a.at);
  return { m, mix24(a.top, b.top, k), mix24(a.low, b.low, k), mix24(a.far_, b.far_, k), mix24(a.mid, b.mid, k), mix24(a.near_, b.near_, k) };
}
int fold(float a, int n) { return (int)fmodf(a, n); }
float hillFar(float w) { return 226 - 13 * sinf(w * .017f) - 8 * sinf(w * .041f + 1); }
float hillMid(float w) { return 256 - 10 * sinf(w * .021f + 2) - 5 * sinf(w * .053f); }
void haze(Cv &c, int x, int y, int w, int h, float a) {   // nuvola: una pillola quasi trasparente
  if (!c.see(x, y, w, h)) return;
  float r = h / 2.0f;
  cover(c, x, y, x + w, y + h, IVORY, BG, [&](int px, int py) {
    float ex = px < x + r ? x + r - px : px > x + w - r ? px - x - w + r : 0, ey = py - y - r;
    float d = r - sqrtf(ex * ex + ey * ey);
    return d <= 0 ? 0 : min(1.0f, d) * a; });
}
void train(Cv &c, float night) {
  const int y = 263, w = 58;
  uint16_t glass = mix(rgb(0x24383F), rgb(0xFFD98A), night);
  if (night > .3f) cover(c, 366, 262, 440, 290, rgb(0xFFE3A0), BG, [&](int px, int py) {   // fascio del faro
    float d = (px - 366) / 74.0f, e = fabsf(py - 276) / (3 + d * 11);
    return e > 1 ? 0 : (1 - d) * (1 - e) * .75f * night; });
  for (int i = 0; i < 4; i++) {
    int x = 126 + i * (w + 3); bool nose = i == 3;
    c.rect(x - 4, y + 13, 5, 3, rgb(0x1B1518));
    box(c, x, y, w, 20, nose ? 9 : 3, CORAL, BG);
    if (nose) c.rect(x, y, 12, 20, CORAL);
    c.rect(x, y + 14, w - (nose ? 3 : 0), 2, IVORY);
    for (int k = 0; k < (nose ? 3 : 4); k++) c.rect(x + 6 + k * 13, y + 5, 8, 6, glass);
    if (nose) box(c, x + 45, y + 4, 9, 7, 3, glass, CORAL);
    for (int k = 0; k < 2; k++) disc(c, x + 12 + k * 33, y + 21, 3.4f, rgb(0x1B1518), BG);
  }
}
void scene(Cv &c, int m) {                    // m: minuto del giorno
  static const uint8_t BAYER[4][4] = { { 0, 8, 2, 10 }, { 12, 4, 14, 6 }, { 3, 11, 1, 9 }, { 15, 7, 13, 5 } };
  Look k = lookAt(m);
  float night = m < 330 || m > 1200 ? 1 : m < 430 ? (430 - m) / 100.0f : m > 1080 ? (m - 1080) / 120.0f : 0;
  for (int y = c.y0; y < c.y1; y++) {         // cielo, con retinatura contro le bande di colore
    uint32_t q = mix24(k.top, k.low, min(256, y * 256 / 245));
    for (int x = c.x0; x < c.x1; x++) {
      int d = BAYER[y & 3][x & 3], R = min(255, (int)((q >> 16) & 255) + d / 2), G = min(255, (int)((q >> 8) & 255) + d / 4), B = min(255, (int)(q & 255) + d / 2);
      c.d->drawPixel(x - c.x0, y - c.y0, (R >> 3) << 11 | (G >> 2) << 5 | B >> 3);
    }
  }
  blend = true;
  if (night > 0) for (int i = 0; i < 46; i++) {
    int x = (i * 197 + 31) % W, y = (i * i * 53 + i * 71) % 196;
    float a = night * (.45f + .4f * sinf(skyT * (.7f + i % 5 * .25f) + i));
    if (!c.see(x - 1, y - 1, 4, 4) || (y > 104 && x > 120 && x < 360)) continue;   // niente stelle tra le scritte
    c.px(x, y, mix(c.under(x, y, BG), IVORY, a));
    if (i % 4 == 0) { c.px(x + 1, y, mix(c.under(x + 1, y, BG), IVORY, a)); c.px(x, y + 1, mix(c.under(x, y + 1, BG), IVORY, a)); c.px(x + 1, y + 1, mix(c.under(x + 1, y + 1, BG), IVORY, a)); }
  }
  // sole di giorno, luna di notte: sorgono e tramontano a destra dell'orologio
  bool day = m >= 390 && m < 1110;
  float up = sinf((day ? (m - 390) / 720.0f : ((m + 330) % 1440) / 720.0f) * PI);
  int sx = 412, sy = 236 - 180 * min(1.0f, up * 1.25f);
  if (hello) ;                                // li' c'e' il QR code
  else if (day) { disc(c, sx, sy, 32, mix(rgb(k.low), GOLD, .35f), BG); disc(c, sx, sy, 23, rgb(0xFFD27A), BG); }
  else cover(c, sx - 22, sy - 22, sx + 22, sy + 22, rgb(0xF3EAD8), BG, [&](int x, int y) {
    float a = 20.5f - sqrtf((x - sx) * (x - sx) + (y - sy) * (y - sy)), b = sqrtf((x - sx + 9) * (x - sx + 9) + (y - sy + 6) * (y - sy + 6)) - 17.5f;
    return min(1.0f, min(a, b)); });
  for (int i = 0; i < 4; i++) {
    int x = W - fold(skyT * (3 + i) + i * 190, W + 170), y = 18 + i * 47 % 150; float a = .16f - .09f * night;
    haze(c, x, y, 120, 16, a); haze(c, x + 28, y - 9, 62, 16, a); haze(c, x + 44, y + 9, 110, 12, a);
  }

  if (c.y1 > 195) {
    uint16_t cf = rgb(k.far_), cm = rgb(k.mid), cn = rgb(k.near_), lamp = rgb(0xFFCF7A);
    for (int x = c.x0; x < c.x1; x++) {
      auto hill = [&](float h, uint16_t col) {
        int t = floorf(h);
        c.px(x, t, mix(c.under(x, t, BG), col, 1 - (h - t)));
        c.rect(x, t + 1, 1, 288 - t, col);
      };
      hill(hillFar(x + landT * 5), cf);
      hill(hillMid(x + landT * 14), cm);
    }
    if (night > .2f) {                        // case illuminate sulla collina
      float w = landT * 14; int first = w / 67;
      for (int i = first; i < first + 9; i++) {
        float hx = i * 67 + i * 29 % 40; int x = hx - w, y = hillMid(hx) + 7 + i % 3 * 3;
        c.rect(x, y, 3, 3, mix(cm, lamp, night)); if (i & 1) c.rect(x + 6, y + 2, 2, 3, mix(cm, lamp, night * .8f));
      }
    }
    int p = fold(landT * 62, 150);
    for (int x = -p; x < W + 150; x += 150) { // pali e filo della ferrovia
      c.rect(x, 238, 3, 50, cn); c.rect(x - 6, 243, 15, 2, cn);
      for (int j = max(x, c.x0); j < min(x + 150, c.x1); j++) { float u = (j - x) / 75.0f - 1; c.px(j, 252 - (int)(8 * u * u), cn); }
    }
    c.rect(0, 287, W, H - 287, cn);
    c.rect(0, 287, W, 2, mix(cn, GREY, .7f));
    for (int x = -fold(landT * 62, 14); x < W; x += 14) c.rect(x, 290, 7, 2, mix(cn, GREY, .35f));
    train(c, night);
    uint16_t dark_ = mix(cn, BG, .45f);
    int f = fold(landT * 96, 260);
    c.rect(0, 311, W, 9, dark_);
    for (int x = -f - 40; x < W + 60; x += 260) { disc(c, x + 20, 312, 13, dark_, BG); disc(c, x + 40, 313, 18, dark_, BG); disc(c, x + 62, 314, 11, dark_, BG); disc(c, x + 170, 315, 12, dark_, BG); }
  }

  blend = false;
}
void pageSaver(Cv &c) {
  scene(c, clockMin < 0 ? 0 : (clockMin + (now_ - clockAt) / 60000) % 1440);
  blend = true;
  if (c.y0 < HOR) {
    text(c, F92, 240, 100, clockText, IVORY, BG, CENTER);
    text(c, F26, 240, 134, dateText, IVORY, BG, CENTER);
    if (meteo.icon >= 0) {
      char b[64];
      snprintf(b, sizeof b, "Domani %d\xB0 / %d\xB0", meteo.lo, meteo.hi);
      int w = max(textW(F26, b), textW(F20, meteo.text)), x = 240 - (w + 58) / 2;
      sky(c, meteo.icon, x + 22, 170); text(c, F26, x + 58, 168, b, IVORY, BG); text(c, F20, x + 58, 191, meteo.text, IVORY, BG);
    }
  }
  blend = false;
}

// ---------- benvenuto ----------
const char *const LINK1 = "github.com/", *const LINK2 = "MarcoLollo22/streamdeck";
const int QN = 29;                            // QR di https:// + LINK1 + LINK2
const uint32_t QR[QN] = { 0x1fccc47f, 0x1049af41, 0x1758105d, 0x175cd45d, 0x174eff5d, 0x105ce641, 0x1fd5557f, 0xe6a00, 0x9103855, 0x1251278f, 0x1d610e7e, 0x99bb709, 0x1a7a2d7c, 0x12793ba4, 0x1b4200de, 0xa766e24, 0x1ada20ef, 0x16612a00, 0x19a065c9, 0xbfb7d3e, 0x1fbacd5, 0x1d181500, 0x1b59707f, 0x1b127241, 0x1f2535d, 0x1d902e5d, 0x138b175d, 0x93e7241, 0x19be137f };
void pageHello(Cv &c) {
  scene(c, 1125);
  blend = true;
  char b[40]; snprintf(b, sizeof b, *friendName ? "Ciao %s!" : "Benvenuto!", friendName);
  text(c, F26, 20, 40, b, rgb(0xFFD27A), BG);
  text(c, F20, 20, 74, "Sul PC apri questo indirizzo:", IVORY, BG);
  text(c, F20, 20, 102, LINK1, rgb(0xFFD27A), BG);
  text(c, F20, 20, 126, LINK2, rgb(0xFFD27A), BG);
  text(c, F20, 20, 165, "Scarica e apri StreamDeck.exe,", IVORY, BG);
  text(c, F20, 20, 188, "poi continua da qui.", IVORY, BG);
  const int S = 6, X = 266 + (198 - QN * S) / 2, Y = 14 + (198 - QN * S) / 2;
  box(c, 266, 14, 198, 198, 10, rgb(0xFFFFFF), BG);
  if (c.see(X, Y, QN * S, QN * S)) for (int y = 0; y < QN; y++) for (int x = 0; x < QN; x++) if (QR[y] >> x & 1) c.rect(X + x * S, Y + y * S, S, S, 0);
  text(c, F15, 365, 228, "Istruzioni sul telefono", IVORY, BG, CENTER);
  blend = false;
}

void drawPage(int p, Cv &c) {
  if (hello) { pageHello(c); return; }
  if (saver) { pageSaver(c); return; }
  header(c, p);
  if (p == DECK) { pageDeck(c); return; }
  deckKey(c);
  Zone z;
  switch (p) {
    case DASH: pageDash(c); quickKeys(c); break;
    case GAME: pageGame(c); quickKeys(c); break;
    case MUSIC:
      pageMusic(c);
      key(c, slot(ZPREV, 0, 3), "prev", PANEL); key(c, slot(ZPLAY, 1, 3), music.state == 2 ? "pause" : "start", PANEL); key(c, slot(ZNEXT, 2, 3), "next", PANEL);
      break;
    case STUDY:
      pageStudy(c);
      key(c, slot(ZSTART, 0, 2), pomo.run ? "pause" : "start", pomo.phase ? MINT : GOLD, BG); key(c, slot(ZSKIP, 1, 2), "next", PANEL);
      break;
    case PRINT:
      pagePrint(c);
      if (c.see(CX, BY, CWID, BH)) {
        box(c, CX, BY, CWID, BH, 12, PANEL, BG);
        char b[40];
        if (job.state == 1 && *job.end) snprintf(b, sizeof b, "Finisce alle %s", job.end); else strcpy(b, job.state == 3 ? "Il piatto \xE8 occupato" : "Nessun orario previsto");
        text(c, F20, CX + CWID / 2, BY + 36, b, job.state == 1 ? IVORY : GREY, PANEL, CENTER);
      }
  }
}

// ---------- scorrimento tra le pagine ----------
// Le pagine stanno affiancate in un mondo largo; cam e' il bordo sinistro dello schermo.
// Il pannello scorre da solo (comando 0x37): si disegnano solo le colonne che entrano.
int cam = 0, goal = 0, curIdx = 0, curPage = DASH, jumpIdx = 0, jumpPage = -1;
bool dragging = false, dirty = false;
void backlight();
int mod(int a, int n) { return (a % n + n) % n; }
int pageAt(int idx) { return jumpPage >= 0 && idx == jumpIdx ? jumpPage : mod(curPage + idx - curIdx, NPAGE); }
bool still() { return !dragging && cam == goal; }
void word16(uint16_t v) { tft.writedata(v >> 8); tft.writedata(v & 255); }
void scrollHW(int off) {
  if (!hw) return;
  tft.writecommand((uint8_t)0x37); word16(rot == 1 ? off : mod(-off, W));
}
void columns(int wx, int w) {                 // colonne del mondo, larghe al massimo BANDW
  while (w > 0) {
    int lx = mod(wx, W), n = min(w, W - lx);
    band.fillSprite(BG);
    Cv c{ &band, lx, 0, lx + n, H };
    drawPage(pageAt((wx - lx) / W), c);
    band.pushSprite(lx, 0, 0, 0, n, H);
    wx += n; w -= n;
  }
}
void scrollTo(int to) {
  while (cam != to) {
    int s = constrain(to - cam, -BANDW, BANDW);
    columns(s > 0 ? cam + W : cam + s, abs(s));
    cam += s;
    scrollHW(mod(cam, W));
  }
}
void refresh(int x, int y, int w, int h) {    // ridisegna un riquadro senza sfarfallio
  if (!still()) { dirty = true; return; }
  for (int ty = y; ty < y + h; ty += TH) for (int tx = x; tx < x + w; tx += TW) {
    int tw = min(TW, x + w - tx), th = min(TH, y + h - ty);
    tile.fillSprite(BG);
    Cv c{ &tile, tx, ty, tx + tw, ty + th };
    drawPage(curPage, c);
    tile.pushSprite(tx, ty, 0, 0, tw, th);
  }
}
void redraw() { refresh(0, 0, W, H); }
void press(int id) {
  int old = pressed;
  pressed = id;
  Zone z[NBTN + 4]; int n = zones(curPage, z);
  for (int i = 0; i < n; i++) if (z[i].id == old || z[i].id == id) refresh(z[i].x, z[i].y, z[i].w, z[i].h);
}
void settle() {
  curPage = pageAt(goal / W); curIdx = goal / W; jumpPage = -1;
  if (curPage != DECK) lastMode = curPage;
  drawn[0] = drawn[1] = -1;
  Serial.printf("VIEW %d\n", curPage);
  if (dirty) { dirty = false; redraw(); }
}
void goTo(int p) {                            // va a una pagina con una sola slide
  if (saver) { saver = false; backlight(); redraw(); }
  if (p == curPage || !still()) return;
  int d = mod(p - curPage, NPAGE);
  jumpIdx = curIdx + (d <= NPAGE / 2 ? 1 : -1); jumpPage = p;
  goal = jumpIdx * W;
}
void animateScroll() {
  if (dragging || cam == goal) return;
  if (!hw) {                                  // senza scorrimento hardware: tendina
    int dir = goal > cam ? 1 : -1;
    for (int i = 0; i < W; i += BANDW) columns(dir > 0 ? goal + i : goal + W - BANDW - i, BANDW);
    cam = goal;
  } else {
    int d = goal - cam, s = d * .3f;
    if (abs(s) < 10) s = d > 0 ? min(d, 10) : max(d, -10);
    scrollTo(cam + constrain(s, -96, 96));
  }
  if (cam == goal) settle();
}

// ---------- impostazioni ----------
void backlight() { analogWrite(TFT_BL, dark ? 12 : (saver ? min((int)lum, 60) : lum) * 255 / 100); }
void loadTouch() {
  uint16_t cal[5] = { 303, 3458, 350, 3304, 7 };  // valori dell'esempio Freenove, rotazione 1
  if (rot == 3) cal[4] = 1;                       // girato di 180: assi invertiti
  char k[5]; snprintf(k, sizeof k, "cal%u", rot);
  if (prefs.getBytesLength(k) == sizeof cal) prefs.getBytes(k, cal, sizeof cal);
  tft.setTouch(cal);
}
void resetScroll() { cam = goal = curIdx = 0; dragging = false; jumpPage = -1; if (hw) scrollHW(0); }
void calibrate() {
  dark = saver = false; backlight(); resetScroll();
  tft.fillScreen(BG);
  Cv c{ &tft, 0, 0, W, H };
  text(c, F20, W / 2, H / 2, "Tocca le frecce negli angoli", IVORY, BG, CENTER);
  uint16_t cal[5];
  tft.calibrateTouch(cal, CORAL, BG, 20);
  char k[5]; snprintf(k, sizeof k, "cal%u", rot);
  prefs.putBytes(k, cal, sizeof cal);
  tft.setTouch(cal);
  now_ = lastPing = lastTouch = millis();
  while (Serial.available()) Serial.read();
  len = 0;
  redraw();
}

// ---------- timer di studio ----------
void pomoSet(int phase, bool run) {
  pomo.phase = phase; pomo.left = pomoTotal() * 60000UL; pomo.end = now_ + pomo.left; pomo.run = run;
}
void pomoToggle() {
  pomo.alert = 0;
  if (pomo.run) { pomo.left = pomoLeft(); pomo.run = false; }
  else { if (!pomo.left) pomo.left = pomoTotal() * 60000UL; pomo.end = now_ + pomo.left; pomo.run = true; }
}
void pomoTick() {
  if (pomo.alert && now_ - pomo.alert > 12000) { pomo.alert = 0; if (curPage == STUDY) redraw(); }
  if (!pomo.run || pomoLeft()) return;
  Serial.printf("TIMER %s\n", pomo.phase ? "pausa" : "studio");
  if (!pomo.phase) pomo.done++;
  pomoSet(!pomo.phase, true);
  pomo.alert = now_ | 1;
  dark = false;
  if (saver) { saver = false; redraw(); }
  backlight();
  goTo(STUDY);
  if (curPage == STUDY) redraw();
}

// ---------- comandi dal PC ----------
void setOnline(bool on) {
  if (on == online) return;
  online = on; dark = false; pressed = NOZONE; backlight();
  if (on) { sweepAt = now_ | 1; saver = false; if (hello) { hello = false; prefs.putBool("pc", true); } backlight(); }
  else {
    for (int &v : stat_) v = -1;
    game.fps = game.avg = -1; *game.name = 0; music.state = 0; job.state = -1;
  }
  makePill(pill, sizeof pill);
  redraw();
}
bool parseButton(const char *s, Button *b, int most) {
  int n = -1, at = 0; unsigned c = 0; char ic[12] = "";
  if (sscanf(s, "%d %x %11s %n", &n, &c, ic, &at) < 3 || !at || n < 0 || n >= most) return false;
  b[n].used = true; b[n].color = rgb(c);
  strlcpy(b[n].icon, ic, sizeof b[n].icon); strlcpy(b[n].label, s + at, sizeof b[n].label);
  return true;
}
template <size_t N> void store(char (&d)[N], const char *s) { strlcpy(d, s, N); }
void area(int p) { if (curPage == p && !saver) refresh(0, 36, W, BY - 40); else if (!still()) dirty = true; }
void handle(char *s) {
  lastPing = now_;
  char *a = strchr(s, ' ');                   // separa comando e argomenti
  const char *v = "";
  if (a) { *a = 0; v = a + 1; }
  auto is = [&](const char *k) { return !strcmp(s, k); };
  if (is("STAT")) {
    char *p = (char *)v;
    for (int &x : stat_) x = strtol(p, &p, 10);
    for (int k = 0; k < 2; k++) {
      memmove(hist[k], hist[k] + 1, NH - 1);
      hist[k][NH - 1] = max(-1, min(100, stat_[k ? GPU : CPU]));
    }
    if (curPage == DASH && !saver) { refresh(318, 40, 162, 146); refresh(8, 190, 464, 58); drawn[0] = drawn[1] = -1; }
  } else if (is("TIME")) {
    clockMin = atoi(v) * 60 + atoi(v + 3); clockAt = now_; clockText[0] = 0;
    store(dateText, strlen(v) > 6 ? v + 6 : "");
  } else if (is("FPS")) {
    sscanf(v, "%d %d %d %d", &game.fps, &game.avg, &game.low, &game.secs);
    memmove(fpsHist, fpsHist + 1, sizeof fpsHist - sizeof *fpsHist); fpsHist[59] = game.fps;
    area(GAME);
  } else if (is("GNAME")) {
    store(game.name, v); game.fps = game.avg = -1;
    for (auto &x : fpsHist) x = -1;
    area(GAME);
  } else if (is("MUS")) {
    int st = music.state, p = musicPos(), d = music.dur;
    sscanf(v, "%d %d %d", &music.state, &music.pos, &music.dur); music.at = now_;
    if (st != music.state && curPage == MUSIC) redraw(); else if (d != music.dur || abs(p - music.pos) > 2) area(MUSIC);
  } else if (is("MTIT")) { store(music.title, v); area(MUSIC); }
  else if (is("ART")) {                       // 1: arriva una copertina, 0: nessuna
    bool on = atoi(v); if (!on && !art.on) return;
    art.on = on; art.got = 0; area(MUSIC);
  } else if (is("ARTP") || is("ARTR")) {      // <primo colore o riga> <dati in base64>
    int n = atoi(v), at = is("ARTP") ? n * 2 : n * AW, k = 0, bits = 0; const char *p = strchr(v, ' ');
    uint8_t *out = is("ARTP") ? (uint8_t *)art.pal : art.px; int room = is("ARTP") ? (int)sizeof art.pal : (int)sizeof art.px;
    if (!p || n < 0) return;
    for (p++; *p && *p != '='; p++) {
      int q = *p >= 'a' ? *p - 71 : *p >= 'A' ? *p - 65 : *p >= '0' ? *p + 4 : *p == '+' ? 62 : 63;
      k = (k << 6 | q) & 0xFFFF; bits += 6;
      if (bits >= 8) { bits -= 8; if (at < room) out[at++] = k >> bits; }
    }
    if (is("ARTR")) { art.got = min(n + 1, AW); if (n % 16 == 15) { if (curPage == MUSIC && !saver) refresh(AX, AY + n - 15, AW, 16); else if (!still()) dirty = true; } }
  }
  else if (is("MART")) { store(music.artist, v); area(MUSIC); }
  else if (is("PRN")) {
    sscanf(v, "%d %d %d %d %d %d %d", &job.state, &job.pct, &job.left, &job.layer, &job.layers, &job.noz, &job.bed);
    if (curPage == PRINT) redraw();
  } else if (is("PNAME")) { store(job.name, v); area(PRINT); }
  else if (is("PEND")) store(job.end, v);
  else if (is("MET")) sscanf(v, "%d %d %d", &meteo.icon, &meteo.lo, &meteo.hi);
  else if (is("METT")) { store(meteo.text, v); if (saver) redraw(); }
  else if (is("PAGE")) { for (auto &b : btn) b.used = false; store(deckName, v); }
  else if (is("BTN")) parseButton(v, btn, NBTN);
  else if (is("QBTN")) parseButton(v, quick, 2);
  else if (is("SHOW")) { if (!online) setOnline(true); else if (curPage == DECK || !still()) redraw(); }
  else if (is("MODE")) { int p = atoi(v); if (p >= 0 && p < NPAGE && pressed == NOZONE) goTo(p); }
  else if (is("SAVE")) {
    bool on = atoi(v);
    if (on != saver && still() && !(on && pressed != NOZONE)) { saver = on; backlight(); redraw(); }
  }
  else if (is("LIM")) limitTemp = constrain(atoi(v), 40, 110);
  else if (is("LUM")) { lum = constrain(atoi(v), 10, 100); backlight(); }
  else if (is("IDLE")) idleBack = max(0, atoi(v));
  else if (is("HW")) { bool on = atoi(v); if (on != hw) { hw = true; resetScroll(); hw = on; redraw(); } }
  else if (is("POMO")) {
    int l[3] = { 25, 5, 15 }; sscanf(v, "%d %d %d", l, l + 1, l + 2);
    bool fresh = !pomo.run && pomo.left == pomoTotal() * 60000UL;
    for (int i = 0; i < 3; i++) pomo.len[i] = constrain(l[i], 1, 180);
    if (fresh) pomoSet(pomo.phase, false);
  }
  else if (is("PAGES")) {
    int n = atoi(v) == 5 ? 5 : 6;
    if (n != NPAGE && still()) { NPAGE = n; if (lastMode >= n) lastMode = DASH; if (curPage >= n) { curPage = DASH; Serial.println("VIEW 1"); } resetScroll(); redraw(); }
  }
  else if (is("GIFT")) {                      // torna alla schermata di benvenuto, come nuovo
    prefs.putBool("pc", false); prefs.putString("nome", v); store(friendName, v);
    resetScroll(); curPage = lastMode = DASH; online = saver = dark = false; hello = true; clockMin = -1; store(clockText, "--:--"); backlight(); redraw();
  }
  else if (is("CAL")) calibrate();
  else if (is("ROT")) { resetScroll(); rot = rot == 1 ? 3 : 1; prefs.putUChar("rot", rot); tft.setRotation(rot); loadTouch(); resetScroll(); redraw(); }
  else if (is("INV")) { inv = !inv; prefs.putBool("inv", inv); tft.invertDisplay(inv); redraw(); }
}

// ---------- tocco ----------
void fire(int id) {
  if (id >= 0 && id < NBTN) Serial.printf("PRESS %d\n", id);
  else switch (id) {
    case ZDECK: goTo(DECK); break;
    case ZBACK: goTo(lastMode); break;
    case ZQ0: case ZQ1: Serial.printf("QPRESS %d\n", id - ZQ0); break;
    case ZPREV: Serial.println("MEDIA prev"); break;
    case ZPLAY: Serial.println("MEDIA play"); break;
    case ZNEXT: Serial.println("MEDIA next"); break;
    case ZSTART: pomoToggle(); redraw(); break;
    case ZSKIP: pomo.alert = 0; pomoSet(!pomo.phase, pomo.run); redraw(); break;
  }
}
void touch() {
  static bool down = false, wake = false;
  static int x0, y0, xl, startCam, vx; static uint32_t seen, t0;
  uint16_t x, y;
  if (tft.getTouch(&x, &y, 400)) {
    seen = lastTouch = now_;
    if (!down) {
      if (!still()) return;
      down = true; x0 = xl = x; y0 = y; t0 = now_; startCam = cam; vx = 0; wake = false;
      if (dark) { dark = false; backlight(); wake = true; return; }
      if (hello) { wake = true; return; }
      Zone z[NBTN + 4]; int n = zones(curPage, z), id = NOZONE;
      for (int i = 0; i < n; i++) if (x >= z[i].x && x < z[i].x + z[i].w && y >= z[i].y && y < z[i].y + z[i].h) id = z[i].id;
      if (saver && id == NOZONE) { saver = false; backlight(); redraw(); wake = true; Serial.println("SVEGLIA"); return; }
      press(id);
      return;
    }
    if (wake) return;
    int dx = x - x0;
    if (!dragging && !saver && abs(dx) > 18 && abs(dx) > abs((int)y - y0)) { press(NOZONE); dragging = true; }
    if (dragging) {
      vx = (vx + ((int)x - xl) * 2) / 2;
      if (hw) scrollTo(cam + constrain(startCam - constrain(dx, -W + 1, W - 1) - cam, -96, 96));
    }
    xl = x;
  } else if (down && now_ - seen > 50) {       // dito sollevato
    down = false;
    if (dragging) {
      int dx = xl - x0; bool flick = seen - t0 < 350 && abs(dx) > 28;
      int step = abs(dx) > 110 || flick ? (dx < 0 ? 1 : -1) : 0;
      dragging = false;
      goal = startCam + step * W;
      if (cam == goal) settle();
    } else if (!wake) { int id = pressed; press(NOZONE); fire(id); }
  }
}

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  prefs.begin("deck", false);
  rot = prefs.getUChar("rot", 1) == 3 ? 3 : 1;
  inv = prefs.getBool("inv", false);
  hello = !prefs.getBool("pc", false);
  prefs.getString("nome", friendName, sizeof friendName);
  tft.init();
  tft.setRotation(rot);
  if (inv) tft.invertDisplay(true);
  tft.writecommand((uint8_t)0x33); word16(0); word16(W); word16(0);   // tutto lo schermo scorre
  scrollHW(0);
  loadTouch();
  tile.createSprite(TW, TH); band.createSprite(BANDW, H);
#ifdef ESP32
  Serial.printf("MEM %d %d libera %u\n", tile.created(), band.created(), ESP.getFreeHeap());
#endif
  for (int &v : stat_) v = -1;
  memset(hist, -1, sizeof hist);
  for (auto &v : fpsHist) v = -1;
  now_ = lastTouch = lastPing = millis();
  sweepAt = now_ | 1;
  makePill(pill, sizeof pill);
  redraw();
  backlight();
}

void loop() {
  now_ = millis();
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { line[len] = 0; len = 0; handle(line); }
    else if (ch != '\r' && len < sizeof line - 1) line[len++] = ch;
  }
  if (online && now_ - lastPing > PC_TIMEOUT) setOnline(false);
  if (!online) {
    if (now_ - lastReady > 1000) { lastReady = now_; Serial.println("READY"); }
    if (!dark && !hello && !pomo.run && now_ - lastPing > 60000 && now_ - lastTouch > 60000) { dark = true; backlight(); }
  }
  touch();
  animateScroll();
  pomoTick();
  if (!still()) { delay(1); return; }
  if (curPage == DECK && idleBack && !saver && pressed == NOZONE && now_ - lastTouch > idleBack * 1000UL) { lastTouch = now_; goTo(lastMode); return; }

  static uint32_t frame = 0; static int sec = -1, piece = 0;
  if (now_ - frame < 33) { delay(2); return; }
  frame = now_;
  if (clockMin >= 0) {                        // l'orologio va avanti anche senza PC
    int m = (clockMin + (now_ - clockAt) / 60000) % 1440; char t[8];
    snprintf(t, sizeof t, "%02d:%02d", m / 60, m % 60);
    if (strcmp(t, clockText)) { store(clockText, t); if (saver) redraw(); else refresh(0, 0, W, 36); }
  }
  char p[sizeof pill]; makePill(p, sizeof p);
  if (strcmp(p, pill)) { store(pill, p); if (!saver) refresh(0, 0, W, 40); }
  bool tick = sec != (int)(now_ / 1000); sec = now_ / 1000;
  if (saver || hello) {                       // paesaggio a ogni giro, cielo un riquadro per volta
    landT = now_ % 3600000 / 1000.0f;
    if (!piece) skyT = landT;
    refresh(0, HOR, W, H - HOR);
    refresh(piece % 3 * TW, piece / 3 * 100, TW, 100);
    piece = (piece + 1) % 6;
    return;
  }
  if (curPage == DASH) {
    float t = sweepAt ? (now_ - sweepAt) / 700.0f : 9;   // all'avvio le lancette vanno a fondo scala
    if (sweepAt && t > 2) sweepAt = 0;
    static bool phase = false; bool ph = (now_ / 400) % 2;
    for (int k = 0; k < 2; k++) {
      int g = max(0, stat_[k ? GPU : CPU]);
      if (t < 1) shown[k] = 100 * t * t * (3 - 2 * t); else shown[k] += (g - shown[k]) * .16f;
      bool alarm = online && stat_[k ? TGPU : TCPU] >= limitTemp;
      if (fabsf(shown[k] - drawn[k]) > .25f || (alarm && ph != phase)) { drawn[k] = shown[k]; refresh(8 + k * 152, 36, 150, 150); }
    }
    phase = ph;
  } else if (curPage == MUSIC && music.state == 2) {   // qui gira il disco, se non c'e' la copertina
    if (!art.on) refresh(64, 118, 56, 56);
    if (tick) refresh(200, 186, 272, 58);
  } else if (curPage == STUDY && (pomo.alert ? now_ % 350 < 40 : tick && pomo.run)) refresh(12, 44, 200, 206);
  else if (curPage == PRINT && job.state == 1 && now_ % 66 < 34) {
    int i = min(23, job.pct * 24 / 100); refresh(36, 180 - i * 6, 144, 48);
  }
}
