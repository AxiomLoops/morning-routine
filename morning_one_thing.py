#!/usr/bin/env python3
"""
Morning One Thing
=================

Leest je goals/areas en je braindump, vraagt Claude wat vandaag het ene
belangrijkste is, schrijft een ochtendnote in je vault en archiveert de
braindump zodat de live inbox leeg en laagdrempelig blijft.

Geen Gmail, geen OAuth, geen GitHub Actions. Het leest lokale bestanden,
doet een API-call en schrijft een note. Dat is alles wat kan breken.

Draait op je Windows laptop. De vault staat daar lokaal via Obsidian Sync,
dus dit script ziet gewoon bestanden op schijf. De note die het wegschrijft
wordt door Obsidian opgepikt en via Sync naar je telefoon geduwd.
"""

import sys
import traceback
from datetime import datetime
from pathlib import Path

import anthropic

# --------------------------------------------------------------------------
# Config. Dit zijn de enige regels die je ooit zou aanraken.
# --------------------------------------------------------------------------
VAULT = Path(r"C:\Users\dorus\life-os\MySecondBrain")
AREAS_DIR = VAULT / "10-Areas"
INBOX_DIR = VAULT / "00-Inbox"
BRAINDUMP = INBOX_DIR / "braindump.md"
ARCHIVE = INBOX_DIR / "braindump-archive.md"
MORNINGS_DIR = INBOX_DIR / "Mornings"
LOGFILE = INBOX_DIR / "morning-one-thing.log"

MODEL = "claude-opus-4-8"
OUTPUT_LANGUAGE = "Nederlands"   # zet op "English" als je dat liever hebt
ARCHIVE_CONTEXT_CHARS = 8000     # hoeveel recente archieftekst meegaat voor patroondetectie

BRAINDUMP_TEMPLATE = (
    "# Braindump\n\n"
    "Dump hier losse gedachten, een per regel of als blokjes. "
    "Wordt elke ochtend verwerkt, gearchiveerd en geleegd.\n\n"
)

SYSTEM_PROMPT = f"""Je bent de dagelijkse focus-partner van Dorus van der Kroft, \
senior consultant en ondernemer. Je taak is om uit zijn goals en wat er in zijn \
hoofd zit het ENE ding te kiezen dat vandaag het zwaarst weegt, en hem dat bot \
en zonder omhaal te geven.

Schrijf in het {OUTPUT_LANGUAGE}. Wees direct en pragmatisch, geen filler, geen \
peptalk, geen complimenten. Gebruik geen gedachtestreepjes (em dashes); gebruik \
komma's, punten of haakjes. Gebruik metrische eenheden.

Kies precies een ding. Niet drie. Als alles tegelijk lijkt te schreeuwen, is dat \
juist het signaal dat je moet snijden: noem het ding dat de meeste andere dingen \
ontgrendelt of de grootste prijs heeft als het blijft liggen. Maak het concreet \
en afbakenbaar genoeg om vandaag te doen, geen vaag thema.

Als je in de braindump of het archief een gedachte ziet die keer op keer \
terugkomt zonder dat er iets mee gebeurt, benoem dat kort onder Signaal. Laat \
Signaal weg als er niks speelt. Verzin niks.

Geef ALLEEN de note terug, exact in dit format, beginnend met de H1, zonder \
inleiding of afsluiting eromheen:

# {{weekdag}} {{datum}}

## The One Thing
{{een concrete actie of focus voor vandaag, een of twee zinnen}}

## Waarom
{{twee tot vier zinnen, afgezet tegen zijn goals}}

## Signaal
{{optioneel, een terugkerend onverwerkt thema, anders deze hele sectie weglaten}}
"""


def log(msg: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
    print(line)
    try:
        with LOGFILE.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def read_areas() -> str:
    if not AREAS_DIR.is_dir():
        return "(geen 10-Areas map gevonden)"
    parts = []
    for md in sorted(AREAS_DIR.glob("*.md")):
        try:
            text = md.read_text(encoding="utf-8").strip()
        except Exception as e:
            text = f"(kon {md.name} niet lezen: {e})"
        parts.append(f"### {md.stem}\n{text}")
    return "\n\n".join(parts) if parts else "(geen .md bestanden in 10-Areas)"


def read_braindump() -> str:
    if not BRAINDUMP.exists():
        return ""
    raw = BRAINDUMP.read_text(encoding="utf-8")
    # Strip de template-koptekst zodat alleen echte dumps overblijven.
    stripped = raw.replace(BRAINDUMP_TEMPLATE, "").strip()
    # Verwijder ook een losse titelregel als de rest leeg is.
    if stripped in ("# Braindump", ""):
        return ""
    return stripped


def read_recent_archive() -> str:
    if not ARCHIVE.exists():
        return ""
    raw = ARCHIVE.read_text(encoding="utf-8")
    return raw[-ARCHIVE_CONTEXT_CHARS:].strip()


def build_user_content(areas: str, braindump: str, archive: str, today: str) -> str:
    blocks = [
        f"Datum vandaag: {today}",
        "## Mijn areas en goals\n" + areas,
    ]
    if braindump:
        blocks.append("## Wat er nu in mijn hoofd zit (braindump van de afgelopen dag)\n" + braindump)
    else:
        blocks.append("## Wat er nu in mijn hoofd zit\n(de braindump is leeg vandaag)")
    if archive:
        blocks.append("## Wat de afgelopen weken bleef hangen (archief, voor patroonherkenning)\n" + archive)
    return "\n\n".join(blocks)


def ask_claude(user_content: str) -> str:
    client = anthropic.Anthropic()  # leest ANTHROPIC_API_KEY uit de omgeving
    msg = client.messages.create(
        model=MODEL,
        max_tokens=1200,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )
    return "".join(b.text for b in msg.content if b.type == "text").strip()


def archive_and_clear_braindump(braindump: str, today: str) -> None:
    """Append de dump aan het archief met datumkop, leeg dan de live inbox."""
    if not braindump:
        return
    header = f"\n\n## {today}\n"
    with ARCHIVE.open("a", encoding="utf-8") as f:
        if not ARCHIVE.exists() or ARCHIVE.stat().st_size == 0:
            f.write("# Braindump archief\n")
        f.write(header + braindump + "\n")
    BRAINDUMP.write_text(BRAINDUMP_TEMPLATE, encoding="utf-8")


def write_morning_note(body: str, date_slug: str) -> Path:
    MORNINGS_DIR.mkdir(parents=True, exist_ok=True)
    note = MORNINGS_DIR / f"{date_slug}.md"
    note.write_text(body + "\n", encoding="utf-8")
    return note


def ensure_scaffold() -> None:
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    MORNINGS_DIR.mkdir(parents=True, exist_ok=True)
    if not BRAINDUMP.exists():
        BRAINDUMP.write_text(BRAINDUMP_TEMPLATE, encoding="utf-8")


def main() -> int:
    now = datetime.now()
    date_slug = now.strftime("%Y-%m-%d")
    today_human = now.strftime("%A %d %B %Y")

    try:
        ensure_scaffold()
        areas = read_areas()
        braindump = read_braindump()
        archive = read_recent_archive()

        user_content = build_user_content(areas, braindump, archive, today_human)
        note_body = ask_claude(user_content)

        note = write_morning_note(note_body, date_slug)
        archive_and_clear_braindump(braindump, date_slug)
        log(f"OK: note geschreven naar {note}")
        return 0
    except Exception as e:
        log(f"FOUT: {e}")
        log(traceback.format_exc())
        # Schrijf een zichtbare note zodat je 's ochtends weet dat het faalde
        # in plaats van een stille mislukking.
        try:
            fail = (
                f"# {today_human}\n\n## The One Thing\n"
                f"De runner faalde vanochtend. Check {LOGFILE.name} in 00-Inbox.\n\n"
                f"## Waarom\nFoutmelding: {e}\n"
            )
            write_morning_note(fail, date_slug)
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
