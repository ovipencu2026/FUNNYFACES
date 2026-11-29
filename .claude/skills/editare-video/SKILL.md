---
name: editare-video
description: Editează clipuri video (Reels, Shorts, TikTok, YouTube) din filmarea brută până la varianta finală, în șase pași separați - tăiere, beat map, look, motion graphics, B-roll + efecte + sunet, verificare - cu Whisper, FFmpeg și HyperFrames. Folosește-l când utilizatorul cere să editeze, taie, monteze, subtitreze, pună grafice sau sunet pe un clip, sau scrie /editare-video. Argument opțional - numele unui singur pas (taiere, beat-map, look, motion, broll-sunet, verificare).
---

# Editare video, pas cu pas

Un singur prompt de tipul „taie greșelile, pune grafice, efecte și fă-l să arate bine” cere de fapt
șase lucruri deodată. Când rezultatul iese prost, nu se știe care dintre ele a greșit. Așa că
lucrăm **un pas pe rând** și **ne oprim după fiecare pas pentru OK-ul utilizatorului**. Nimic nu se
construiește peste o greșeală pe care el nu a văzut-o.

Fiecare pas merge și singur. Dacă utilizatorul vrea doar tăieturi curate, ne oprim după pasul 1.
Cu un argument (de ex. `/editare-video taiere`), rulează doar pasul acela.

## Reguli fixe (se aplică la orice clip, fără excepție)

1. **Clipul nu începe niciodată pe negru.** Primul cadru e o imagine reală, vizibilă. Fără fade-in din
   negru pe primul cadru, nici pe video, nici pe o grafică pe tot ecranul.
2. **Textul de deschidere (hook), dacă există, e vizibil complet din cadrul 0.** Grafica hook nu are
   animație de intrare de la opacitate 0 la timpul 0: la `t=0` e deja pe ecran, întreagă și lizibilă.
3. Ambele se verifică la pasul 6 (`frames.py` le testează automat și iese cu eroare dacă sunt încălcate).
   Un clip care pică verificarea nu se predă.

Unde e muncă identică de fiecare dată, rulează scripturile din `scripts/`: costă puțini tokeni și dau
mereu același rezultat. Ce ține de judecată (ce dublă rămâne, unde merge o grafică) rămâne la Claude.
Ce ține de gust (dacă arată premium) rămâne la utilizator.

## Unelte

| Unealtă | La ce folosește | Verificare |
|---|---|---|
| `faster-whisper` (Python) | transcriere cu secunda exactă a fiecărui cuvânt | `python3 -c "import faster_whisper"` |
| `ffmpeg` / `ffprobe` | tăiere, lipire, suprapunere, sunet, cadre | `ffmpeg -version` |
| `hyperframes` (npm, HeyGen) | grafice animate din HTML + GSAP, randate în MP4/MOV | `hyperframes --help` |
| Playwright + Chromium | înregistrare de ecran pentru B-roll cu site-uri | `node -e "require('playwright')"` |

Dacă lipsește ceva: `pip3 install faster-whisper` și `npm i -g hyperframes@0.9.106`.
Modelele Whisper se descarcă de pe Hugging Face: în mediul cloud trebuie permise `huggingface.co`,
`us.aws.cdn.hf.co` și `cas-server.xethub.hf.co`. Pentru română folosește modelul `small` sau `medium`,
niciodată unul `.en`.

**Reguli de lucru:**
- Lucrează într-un folder de proiect separat (de ex. `video/<nume-clip>/` în scratchpad). Originalul nu se
  modifică niciodată; fiecare pas scrie un fișier nou: `raw.mp4` → `cut.mp4` → `gfx.mp4` → `final.mp4`.
- Fișierele video NU se pun în git decât dacă utilizatorul cere asta.
- Claude nu aude video-ul. Citește transcrierea și se uită la cadre (`frames.py`).

## Pasul 1 - Tăierea

Elimină greșelile, dublele (aceeași replică spusă din nou) și pauzele mai lungi de 0,5 s.
Din fiecare replică rămâne **ultima dublă curată**.

```bash
S=.claude/skills/editare-video/scripts
python3 $S/transcribe.py raw.mp4 --lang ro --model small [--prompt "nume de brand, locuri"]
python3 $S/cut.py plan raw.words.json --max-gap 0.5     # scrie raw.cut.json
```
Citește lista de segmente și **șterge din `raw.cut.json`** segmentele care sunt greșeli sau duble
(când aceeași frază apare de două ori, o păstrezi pe ultima). Apoi:
```bash
python3 $S/cut.py render raw.mp4 raw.cut.json -o cut.mp4 [--av-offset 0.04]
```
- **Sincronizarea imagine-sunet:** unele camere dau imaginea puțin în urma sunetului (gura pare întârziată).
  Verifică pe `frames.py --every 0.1` într-o zonă cu vorbire. Dacă e decalaj, setează `--av-offset`
  (secunde, pozitiv = imaginea e în urmă) și notează valoarea camerei la „Lecții învățate”.
- O replică greșită (de ex. un preț schimbat) nu cere refilmarea întregului clip: utilizatorul filmează doar
  replica, o transcrii și înlocuiești segmentul vechi cu noul fișier.
- Arată-i utilizatorului: lista finală de segmente, durata înainte/după, și oprește-te pentru OK.

## Pasul 2 - Beat map (planul graficelor)

Înainte să construiești vreo grafică, împarte clipul tăiat în „beats” (bucăți mici) și scrie `beatmap.md`:
pentru fiecare beat, intervalul de timp, textul spus și ce vede privitorul:
**doar filmarea**, **grafică mică peste filmare** sau **grafică pe tot ecranul**, plus motivul.

Regula: un beat primește grafică **doar** dacă se spune un număr, o listă sau ceva ce se poate vedea.
Restul rămâne filmare curată. Mai puține grafice arată mai premium (în clipurile de referință, grafica
e pe ecran cam un sfert din timp).

Verifică la final că **fiecare număr spus e același cu numărul de pe ecran** (dacă spui „trei pași”,
pe ecran sunt trei, nu șase). Oprește-te pentru OK.

## Pasul 3 - Look (sistemul de design)

Toate graficele citesc un singur sistem de design: `references/design.md`. Se modifică acel fișier,
nu graficele una câte una. **Dacă `references/design.md` nu există încă**, creează-l înainte de prima
grafică, pornind de la ce există deja în acest repo (culori și fonturi din CSS, logo, poze) și de la
ce îi place utilizatorului:
1. Utilizatorul dă 2-4 capturi de ecran cu design-uri care îi plac. Descrie culorile, fonturile și starea
   pe care le vezi **înainte** să construiești ceva; el corectează descrierea, nu graficele.
2. Salvează look-ul în `references/design.md`: o culoare de accent, două fonturi, spațiere, zone sigure,
   mișcare. Include și regulile fixe de mai sus la secțiunea Mișcare.
3. Fă trei cadre de test pe cadre reale din clip: un titlu, un număr mare, o listă de trei.
   O singură notă pe rând, ca să se vadă ce schimbare a ajutat.

Fonturile se pun ca fișiere `.woff2` în `fonts/` lângă `index.html`-ul graficii (din `node_modules`,
`@fontsource/...`, sau din pachetul npm al fontului). Ia obligatoriu și varianta `latin-ext`: fără ea,
ă, â, î, ș, ț ies în fontul de rezervă.

## Pasul 4 - Motion (graficele animate)

1. **Storyboard din cadre statice, înainte de orice animație.** Pentru fiecare grafică din beat map,
   fă un cadru static pe cadrul real din clip, cu replica scrisă dedesubt. Caută: grafică peste o față
   sau peste subiect, text care iese din ecran, orice nu arată bine. Se repară în secunde pe un cadru
   static; pe o animație randată costă o randare întreagă. Oprește-te pentru OK.
2. **Mișcarea:** dacă nu se specifică, iese rapidă și săltăreață. Mișcarea proiectului e în
   `references/design.md`. Dacă utilizatorul dă 2-4 clipuri de mișcare care îi plac,
   adaugă descrierea lor acolo.
3. **Mai întâi biblioteca:** caută în `library/` o grafică care se potrivește și refolosește-o cu
   schimbări mici. Construiește una nouă doar când nimic nu se potrivește, și salveaz-o în `library/`.
4. **Construiește o singură grafică întâi**, verific-o, apoi pe restul (în paralel, cu subagenți, dacă
   sunt multe). O greșeală în prima grafică se repară o dată, nu de șase ori.

```bash
cp -r .claude/skills/editare-video/library/<grafica> g/01-titlu   # sau: hyperframes init g/01-titlu --example blank --resolution portrait --non-interactive
hyperframes lint g/01-titlu
hyperframes render g/01-titlu --format mov -o g/01-titlu.mov --quiet       # MOV = fundal transparent
```
Apoi le pui peste clip, după timp:
```bash
# overlays.json: [{"file":"g/01-titlu.mov","start":1.2,"w":1080}, {"file":"broll/x.mp4","start":6,"dur":2.5,"fullscreen":true}]
python3 $S/compose.py cut.mp4 overlays.json -o gfx.mp4
```
**Grafica de deschidere (hook)** e excepția de la animația de intrare: pune-o cu `"start": 0` și scoate
din timeline-ul ei `fromTo`-ul de la opacitate 0 (sau începe-l de la starea finală), ca să fie întreagă
din cadrul 0. Restul graficelor intră cu ~0,2 s **înainte** de cuvântul căruia îi corespunde. Pentru texte pe tot ecranul sau
subtitrări doar pe cuvinte-cheie, folosește timpii din `raw.words.json` (atenție: după tăiere timpii se
mută; recalculează pe `cut.mp4` cu `transcribe.py cut.mp4`).

## Pasul 5 - B-roll, efecte și sunet

**B-roll** (imagini cu ce se spune, în timp ce vocea continuă): găsește în beat map fiecare replică ce
numește ceva vizibil. Surse, în ordinea preferinței:
1. Filmări reale (ale utilizatorului, poze și clipuri din acest repo).
2. Înregistrare de ecran a unui site real (Playwright, `recordVideo`): derulare lentă până la partea
   despre care se vorbește, zoom, un chenar cu o etichetă scurtă.
3. Stock gratuit (de ex. Pixabay, Pexels; în mediul cloud hostul trebuie să fie permis).
4. Clip generat cu AI (Higgsfield, conectat ca MCP) doar pentru replici pe care nicio filmare reală nu le
   poate arăta. **Costă credite:** scrie lista de prompturi și costul estimat, cere OK, generează unul
   singur întâi. Unul-două clipuri AI pe video, nu pe fiecare replică.

**Efecte:** utilizatorul le descrie ca unui editor uman („trei carduri care apar pe rând, câte unul pe
fiecare cuvânt”, „numărul se derulează cifră cu cifră”, „subtitrare doar pe cuvintele-cheie”).
Le construiești în HyperFrames și le salvezi în `library/`.

**Sunet:**
```bash
python3 $S/sound.py gfx.mp4 -o final.mp4 [--music muzica.mp3 --music-db -22] [--sfx sfx.json]
```
Curăță vocea (filtru trece-sus, reducere de zgomot, compresie), coboară muzica automat când se vorbește
și normalizează la -14 LUFS pentru YouTube, Instagram și TikTok. Un efect sonor moale **doar** când intră
o grafică, în rest liniște. Dacă poți distinge efectul sonor în timp ce vorbești, e prea tare.
(Auphonic dă o curățare mai bună a vocii, dar cere un cont API plătit; întreabă înainte.)

## Pasul 6 - Verificarea (Claude se uită la video)

„Arată bine?” fără să te fi uitat la video nu e o verificare. Uită-te cadru cu cadru:
```bash
python3 $S/frames.py final.mp4 --every 0.5          # foi de cadre cu timpul pe fiecare cadru
python3 $S/frames.py final.mp4 --every 0.1 --start 4 --end 6   # zoom pe o zonă suspectă
```
Citește foile PNG cu Read și verifică în **două runde separate** (dacă cauți totul deodată, scapi lucruri):
1. **Mișcarea:** o grafică ce apare de două ori, una care trece prea repede, text care apare după ce
   cuvântul a fost deja spus, grafică ce „sare” pe ecran în loc să intre lin.
2. **Persoana / subiectul:** grafică peste față sau peste subiect, o vorbă spusă de două ori (tăiere ratată),
   buze nesincronizate cu vocea.

Înainte de cele două runde, **regulile fixe**: `frames.py` verifică primul cadru (nu e negru, nu e un
fade-in din negru) și iese cu cod de eroare dacă pică. Apoi uită-te tu la primul cadru din prima foaie:
textul de deschidere trebuie să fie complet vizibil deja la `00:00:00.000`. Afișează și volumul.

Repară **doar** secțiunea cu problema, nu re-edita tot clipul. Verificarea vede doar imagini, nu aude:
spune-i utilizatorului să asculte o dată cu căști.

## După fiecare notă a utilizatorului

Repar-o, apoi **actualizează regula din acest skill** (secțiunea potrivită sau „Lecții învățate”), ca
greșeala să nu mai apară în clipul următor. O notă se dă o singură dată.

## Lecții învățate

- faster-whisper 1.2.1 + av 19 nu deschide fișiere direct (`metadata_errors`); `transcribe.py` decodează
  audio cu ffmpeg. Nu reveni la `model.transcribe(path)`.
- Fără `latin-ext` în fonturi, ă/ș/ț ies în fontul de rezervă.
