"""Report changes in public research material. No remote text is executed or sent to an AI."""
import argparse
import base64
import datetime as dt
import difflib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

MY = dt.timezone(dt.timedelta(hours=8))
HERE = Path(__file__).resolve().parent
PROJECT = "frm4creator-design/Aidrama"
REPO = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*")
REV = re.compile(r"[0-9a-f]{40}")
LIMIT = 1_000_000
QUERIES = ("screenwriting dialogue", "cinematography camera blocking", "storyboard continuity",
           "image to video generation", "video editing", "audio mixing",
           "short drama screenplay", "shot composition", "animatic storyboard",
           "video diffusion", "subtitle alignment", "sound design")


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirect blocked. Check the repository address.")


def api(path, **params):
    url = "https://api.github.com/" + path + "?" + urlencode(params)
    headers = {"User-Agent": "AIGC-research", "Accept": "application/vnd.github+json"}
    if os.environ.get("AIGC_GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["AIGC_GITHUB_TOKEN"]
    with build_opener(DirectOnly()).open(Request(url, headers=headers), timeout=15) as r:
        data = r.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Response exceeds the size limit")
    return json.loads(data)


def read_file(repo, path, ref=None):
    opt = {"ref": ref} if ref else {}
    doc = api(f"repos/{repo}/contents/{quote(path)}", **opt)
    if doc["type"] != "file" or doc["encoding"] != "base64":
        raise ValueError("Expected a text file")
    data = base64.b64decode(doc["content"])
    if not data or len(data) > 300_000:
        raise ValueError("Empty or oversized document")
    return data.decode("utf-8")


def delta(old, new, terms):
    """Count changed lines that touch curated topics, without publishing source text."""
    if old == new:
        return "Watched file unchanged"
    lines = list(difflib.unified_diff(old.splitlines(), new.splitlines(), n=0))[2:]
    changed = [s[1:].casefold() for s in lines if s.startswith(("+", "-"))]
    hits = [t for t in terms if any(t.casefold() in row for row in changed)]
    return f"{len(changed)} lines added or removed. " + (
        "Mentions " + ", ".join(hits) if hits else "No tracked terms in the diff")


def inspect(entry):
    repo, path, old = entry["repo"], entry["path"], entry["reviewed"]
    head = api(f"repos/{repo}/commits", per_page=1)[0]["sha"]
    if not REV.fullmatch(head):
        raise ValueError("Invalid revision")
    if head == old:
        return "No new revision"
    info = delta(read_file(repo, path, old), read_file(repo, path, head), entry["terms"])
    url = f"https://github.com/{repo}"
    return (f"{info}. [Current file]({url}/blob/{head}/{quote(path)}) · "
            f"[Repo diff]({url}/compare/{old}...{head}) · `{head}`")


def discover(entries, day):
    seen = {e["repo"].lower() for e in entries} | {PROJECT.lower()}
    prior = read_file(PROJECT, "RESEARCH.md")
    seen.update(s.lower() for s in re.findall(r"github\.com/(" + REPO.pattern + r")", prior))
    topic = QUERIES[(day - 1) % len(QUERIES)]
    page = api("search/repositories", q=f"{topic} stars:>=20 archived:false fork:false",
               sort="updated", order="desc", per_page=20)
    picks = []
    for item in page["items"]:
        name = item["full_name"]
        if REPO.fullmatch(name) and name.lower() not in seen:
            picks.append(f"- [{name}](https://github.com/{name})")
            seen.add(name.lower())
        if len(picks) == 3:
            break
    return [f"Search for **{topic}**. Unreviewed leads only.", ""] + (
        picks or ["No new candidates in the first 20 results."])


def render(entries, live=False, search=False):
    today = dt.datetime.now(MY).date()
    mode = "Live check" if live else "Offline reading list"
    out = [f"# AIGC · {mode} · {today}", "",
           "Compare with the last reviewed revision. Test a change before adopting it.",
           "", "## Watchlist", ""]
    issues = 0
    for e in entries:
        name, rev, file = e["repo"], e["reviewed"], e["path"]
        if not REPO.fullmatch(name) or not REV.fullmatch(rev):
            raise ValueError("Invalid watchlist entry")
        url = f"https://github.com/{name}/blob/{rev}/{quote(file)}"
        status = "Saved note only"
        if live:
            try:
                status = inspect(e)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                issues += 1
                status = f"Unavailable ({getattr(exc, 'code', type(exc).__name__)}). Retry before drawing conclusions."
        out.extend([f"### {e['topic']} · [{name} at {rev[:8]}]({url})", "",
                    f"**{e['license_hint']}** (metadata hint) · {status}", "",
                    e["note"], "", "**Experiment** — " + e["trial"], ""])
    if search:
        out += ["## New leads", ""]
        try:
            out += discover(entries, today.toordinal())
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            issues += 1
            out.append(f"Search incomplete ({getattr(exc, 'code', type(exc).__name__)}).")
    out += ["", f"**{issues} incomplete checks.** Choose one measurable problem. "
            "Keep a record even when you reject an idea.", ""]
    return "\n".join(out), issues


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="Compare the public files with reviewed commits")
    cli.add_argument("--discover", action="store_true", help="Also search for up to three leads")
    args = cli.parse_args()
    if args.discover and not args.live:
        cli.error("--discover needs --live")
    notes, errors = render(json.loads((HERE / "sources.json").read_text(encoding="utf-8")),
                           args.live, args.discover)
    sys.stdout.write(notes)
    sys.exit(1 if errors else 0)
