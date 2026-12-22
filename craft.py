"""Trusted, independent edits to the Aidrama prompt builder and exported producer report.
Each entry contains a full implementation and one narrower alternative to evaluate.
No source text, model response or studio plan is interpolated into executable code.
"""
from textwrap import indent

STAGES = {
    "Scriptwriting": ("payoff", "readthrough"),
    "Directing": ("blocking", "reaction", "handset"),
    "Storyboarding": ("panels", "axis"),
    "AI video generation": ("firstframe", "reference"),
    "Editing": ("conform", "handles", "source", "clock", "blank"),
    "Sound design": ("spots", "duck"),
}
STAGE = {key: stage for stage, keys in STAGES.items() for key in keys}
TITLES = {
    "payoff": "Trace script setups to their payoffs in viewing order",
    "readthrough": "Build a timed actor read-through with preceding action cues",
    "blocking": "Carry blocking and eyeline marks into the correct video beat",
    "reaction": "Budget time for performance outside lip sync",
    "panels": "Compile timed storyboard panels with framing and reference titles",
    "axis": "Review screen direction reversals across related panels",
    "firstframe": "Anchor the opening still to the first shot in each job",
    "reference": "Bind every video beat to its ordered image reference",
    "conform": "Map edit decisions back to source time across reused jobs",
    "handles": "Calculate unused source tails and retime shortages per job",
    "spots": "Separate dialogue, effects and ambience in the spotting sheet",
    "duck": "Coalesce music duck windows around timed dialogue",
}
REPORT = "    if r.get('qc'):lines+="
BEAT = "            steps.append(f"
STILL = ("        out.append(dict(id=job['id'],seconds=job['seconds'],images=list(dict.fromkeys(refs)),\n"
         "            setup=job['setup'],still=job['setup']+' '+p['visual']+")
EDITS = {}


def register(key, code, detail, simpler, anchor=REPORT):
    """Use stable source landmarks. A changed or ambiguous landmark disables the recipe."""
    assert code.count(detail) == 1
    EDITS[key] = (anchor, code.replace(detail, simpler), code)


def recipe(key, index):
    anchor, *variants = EDITS[key]
    block = indent(variants[index].strip(), ' ' * (len(anchor) - len(anchor.lstrip())))
    suffix = anchor + ("still_marks+" if key == 'firstframe' else "")
    return anchor, block + '\n' + suffix


register("payoff", """
# Optional plant / paysOff identifiers refer to explicit script beats.
plants = {}
for beat in p['shots']:
    payoff = str(beat.get('paysOff') or '').strip()
    plant = str(beat.get('plant') or '').strip()
    if payoff:
        origin = plants.get(payoff, '待补铺垫')
        lines.append(f"- 回收 {payoff} · {origin} → {beat['id']}")
    if plant:
        plants[plant] = beat['id']
""", "plants.get(payoff, '待补铺垫')", "next(reversed(plants.values()), '待补铺垫')")

register("readthrough", """
lines.append('## 演员试读 · 镜头时间窗')
previous = '开场'
for beat in p['shots']:
    if str(beat.get('line') or '').strip():
        span = f"{beat['start']:.2f}–{beat['end']:.2f}"
        lines.append(f"- {span} · {beat['speaker']} [{beat['voice']}] · 接 {previous} · {beat['line']}")
    previous = beat.get('action') or beat['id']
""", "previous = beat.get('action') or beat['id']", "previous = beat['id']")

register("blocking", """
for field, label in (('blocking', 'Blocking'), ('eyeline', 'Eyeline')):
    mark = str(r.get(field) or '').strip()
    if mark:
        camera += f" {label}: {mark}."
""", "(('blocking', 'Blocking'), ('eyeline', 'Eyeline'))", "(('blocking', 'Blocking'),)", BEAT)

register("reaction", """
lines.append('## 表演 · 非对嘴可用时间（含停顿，不推断反应位置）')
for beat in p['shots']:
    span = beat['end'] - beat['start']
    sync = beat.get('sync', 0) if beat.get('voice') == '现场' else 0
    remaining = max(0, span - sync)
    lines.append(f"- {beat['id']} · 非对嘴 {remaining:.2f}s · {beat.get('expression') or '待排练'}")
""", "max(0, span - sync)", "span")

register("panels", """
lines.append('## 分镜 · 画面与转场')
art = {a['id']: a.get('title') or a['id'] for a in p['assets']}
for number, beat in enumerate(p['shots'], 1):
    ref = art.get(beat.get('asset'), '待补参考')
    framing = str(beat.get('framing') or '').strip() or '机位待定'
    lines.append(f"- P{number:02} · {beat['start']:.2f}–{beat['end']:.2f} · {ref} · {framing}"
                 f" · {beat.get('action', '')} → {beat.get('transition', '')}")
""", "art.get(beat.get('asset'), '待补参考')", "beat.get('asset') or '待补参考'")

register("axis", """
# Track the same moving subject only. A wide reset can re-establish geography.
directions = {}
for beat in p['shots']:
    if beat.get('resetAxis') is True:
        directions.clear()
    subject = str(beat.get('axisSubject') or '').strip()
    side = str(beat.get('screenDirection') or '').strip().lower()
    if subject and side in ('left', 'right'):
        if subject in directions and directions[subject][0] != side:
            lines.append(f"- 复核轴线 {subject} · {directions[subject][1]} → {beat['id']}")
        directions[subject] = (side, beat['id'])
""", "if beat.get('resetAxis') is True:\n        directions.clear()", "")

# The opening pose is opt-in. Never use a later reveal or a full action as a still.
register("firstframe", """
still_marks = ''
opening = next((shot for shot in p['shots'] if shot['job'] == job['id']), {})
for field, label in (('openingPose', 'Initial pose'), ('framing', 'Composition')):
    value = str(opening.get(field) or '').strip()
    if value:
        still_marks += f" {label}: {value}."
""",
         "(('openingPose', 'Initial pose'), ('framing', 'Composition'))",
         "(('openingPose', 'Initial pose'),)", STILL)

register("reference", """
# Match the same first-use order as the exported images list.
order = list(dict.fromkeys([*refs, r.get('asset')]))
if r.get('asset') and set(order).issubset({item['id'] for item in p['assets']}):
    camera += f" Match reference image {order.index(r['asset']) + 1}."
""", "order.index(r['asset']) + 1", "len(refs) + 1", BEAT)

register("conform", """
lines.append('## 回套 · 成片时间 → 原片时间（秒）')
offsets = {}
for beat in p['shots']:
    clip = beat.get('job')
    cut = f"{beat['start']:.2f}–{beat['end']:.2f}"
    if not clip:
        lines.append(f"- {cut} → 插镜 {beat['id']}")
        continue
    first = offsets.get(clip, 0)
    length = beat['end'] - beat['start'] + (p['speed'] - 1) * beat.get('sync', 0)
    offsets[clip] = first + length
    lines.append(f"- {cut} → {clip} {first:.2f}–{offsets[clip]:.2f}")
""", "offsets.get(clip, 0)", "0")

register("handles", """
lines.append('## 原片余量 · 仅估算尾部，不自动延长订单')
for job in p['jobs']:
    need = sum(beat['end'] - beat['start'] + (p['speed'] - 1) * beat.get('sync', 0)
               for beat in p['shots'] if beat['job'] == job['id'])
    delta = job['seconds'] - need
    label = '未使用' if not need else ('缺' if delta < -0.001 else '余')
    lines.append(f"- {job['id']} · {label} {abs(delta):.2f}s")
""", " + (p['speed'] - 1) * beat.get('sync', 0)", "")

register("spots", """
lines.append('## 声音分轨 · 镜头时间窗（秒）')
for beat in p['shots']:
    cue = f"{beat['start']:.2f}–{beat['end']:.2f}"
    if str(beat.get('line') or '').strip():
        lines.append(f"- {cue} · DX/{beat.get('voice') or '待定'} · {beat['speaker']} · {beat['line']}")
    for field, lane in (('foley', 'FX'), ('ambience', 'AMB')):
        value = str(beat.get(field) or '').strip()
        if value:
            lines.append(f"- {cue} · {lane} · {value}")
""", "(('foley', 'FX'), ('ambience', 'AMB'))", "(('foley', 'FX'),)")

register("duck", """
# Optional local dialogue bounds in seconds. Use the full shot for unknown bounds.
windows = []
for beat in p['shots']:
    if not str(beat.get('line') or '').strip():
        continue
    start, end = beat['start'], beat['end']
    left, right = beat.get('lineIn', 0), beat.get('lineOut', end - start)
    if not (type(left) in (int, float) and type(right) in (int, float)
            and 0 <= left < right <= end - start):
        left, right = 0, end - start
    attack = max(0, start + left - 0.10)
    release = min(p['duration'], start + right + 0.25)
    if attack < release:
        windows.append((attack, release))
merged = []
for attack, release in sorted(windows):
    if merged and attack <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], release)
    else:
        merged.append([attack, release])
if merged:
    lines.append('## 音乐避让建议 · 含提前 0.10s 和延后 0.25s，试听后定增益')
    lines.extend(f"- BGM ↓ {a:.2f}–{b:.2f}s" for a, b in merged)
""", "for a, b in merged", "for a, b in windows")


def cases(*rows):
    """Use the first four counterfactuals for search, keep the last four for confirmation."""
    assert len(rows) == 8
    return list(rows[:4]), list(rows[4:])


def examples(topic):
    # Row = changes to successive shots, required text, optional expected presence.
    if topic == "payoff":
        return cases(
            ([{"plant": "ring"}, {"paysOff": "ring"}], "回收 ring · S01 → S02"),
            ([{"plant": "ring"}, {"paysOff": "key"}], "回收 key · 待补铺垫 → S02"),
            ([{"paysOff": "key"}, {"plant": "key"}], "待补铺垫 → S01"),
            ([], "回收 ", False),
            ([{"plant": "A"}, {"plant": "B"}, {"paysOff": "A"}], "回收 A · S01 → S03"),
            ([{"plant": " A "}, {}, {}, {"paysOff": "A"}], "回收 A · S01 → S04"),
            ([{"plant": "A", "paysOff": "A"}], "待补铺垫 → S01"),
            ([{"paysOff": " "}], "回收 ", False))
    if topic == "readthrough":
        return cases(
            ([], "0.00–7.50 · 客人甲 [现场] · 接 开场 · Ini payung saya"),
            ([{"action": "knock"}], "接 knock · Ada nama"),
            ([{"voice": "设备", "sync": 0}], "客人甲 [设备]"),
            ([{"line": ""}], "接 开场", False),
            ([{}, {"action": "turn", "line": ""}], "接 turn · Nama"),
            ([{}, {"voice": "OS", "sync": 0}], "7.50–15.00 · 客人乙 [OS]"),
            ([{"line": "  "}], "客人甲 [现场] · 接 开场", False),
            ([{}, {}, {"speaker": "Ali"}], "15.00–22.50 · Ali [现场]"))
    if topic == "blocking":
        return cases(
            ([{"blocking": "by door"}], "Blocking: by door."),
            ([{"eyeline": "left"}], "Eyeline: left."),
            ([{}, {"eyeline": "right"}], "Eyeline: right", False),
            ([{"eyeline": " "}], "Eyeline:", False),
            ([{"blocking": " near glass ", "eyeline": "down"}], "Blocking: near glass. Eyeline: down."),
            ([{}, {"job": "A", "eyeline": "up"}], "Eyeline: up."),
            ([{"blocking": None}], "Blocking:", False),
            ([{"eyeline": "door", "voice": "OS", "line": "HIDDEN", "sync": 0}], "HIDDEN", False))
    if topic == "reaction":
        return cases(
            ([], "S01 · 非对嘴 5.00s"),
            ([{"sync": 7.5}], "S01 · 非对嘴 0.00s"),
            ([{"voice": "OS", "sync": 0}], "S01 · 非对嘴 7.50s"),
            ([], "S01 · 非对嘴 7.50s", False),
            ([{}, {"sync": 1.25}], "S02 · 非对嘴 6.25s"),
            ([], "S04 · 非对嘴 7.50s · 侧光"),
            ([{"sync": 9}], "S01 · 非对嘴 -", False),
            ([{}, {}, {"expression": ""}], "S03 · 非对嘴 5.00s · 待排练"))
    if topic == "panels":
        return cases(
            ([], "P01 · 0.00–7.50 · 争伞 · 机位待定"),
            ([{"framing": "wide"}], "争伞 · wide · 两只手"),
            ([{"asset": "r2"}], "P01 · 0.00–7.50 · 同名"),
            ([{"asset": "none"}], "P01 · 0.00–7.50 · 待补参考"),
            ([{}, {}, {}, {"framing": "macro"}], "P04 · 22.50–30.00 · 刻字 · macro"),
            ([{}, {"asset": "r0"}], "P02 · 7.50–15.00 · 争伞"),
            ([{"action": "lift", "transition": "blink"}], "lift → blink"),
            ([{"framing": " "}], "P01 · 0.00–7.50 · r0", False))
    if topic == "axis":
        left = dict(axisSubject="runner", screenDirection="left")
        right = dict(left, screenDirection="right")
        return cases(
            ([left, right], "复核轴线 runner · S01 → S02"),
            ([left, dict(right, resetAxis=True)], "复核轴线", False),
            ([left, left], "复核轴线", False),
            ([left, dict(right, axisSubject="car")], "复核轴线", False),
            ([right, {}, left], "复核轴线 runner · S01 → S03"),
            ([right, {"resetAxis": True}, left], "复核轴线", False),
            ([right, dict(left, screenDirection=" LEFT ")], "复核轴线 runner"),
            ([left, dict(right, screenDirection="towards")], "复核轴线", False))
    if topic == "firstframe":
        return cases(
            ([{"openingPose": "hands apart"}], "Initial pose: hands apart."),
            ([{"framing": "wide"}], "Composition: wide."),
            ([{}, {"openingPose": "late"}], "Initial pose: late", False),
            ([{"openingPose": " "}], "Initial pose:", False),
            ([{"job": "B"}, {"job": "A", "framing": "side"}], "Composition: side."),
            ([{"openingPose": " ready ", "framing": "tight"}], "Initial pose: ready. Composition: tight."),
            ([{}, {"job": "A", "openingPose": "spoiler"}], "spoiler", False),
            ([{"line": "SECRET", "openingPose": "neutral"}], "SECRET", False))
    if topic == "reference":
        return cases(
            ([], "Match reference image 1."),
            ([{}, {"job": "A"}], "Match reference image 2."),
            ([{}, {"job": "A", "asset": "r0"}], "Match reference image 2.", False),
            ([{"asset": "unknown"}], "Match reference image", False),
            ([{}, {"job": "A"}, {"job": "A", "asset": "r0"}], "Match reference image 3.", False),
            ([{}, {"job": "A"}, {"job": "A"}], "Match reference image 3."),
            ([{"asset": "r3"}], "Match reference image 1."),
            ([{}, {}, {"job": "A"}], "Match reference image 2."))
    if topic == "conform":
        return cases(
            ([], "0.00–7.50 → A 0.00–7.75"),
            ([{}, {"job": "A"}], "7.50–15.00 → A 7.75–15.50"),
            ([], "22.50–30.00 → 插镜 S04"),
            ([], "7.50–15.00 → B 7.75", False),
            ([{}, {}, {"job": "A"}], "15.00–22.50 → A 7.75–15.50"),
            ([{"voice": "设备", "sync": 0}], "0.00–7.50 → A 0.00–7.50"),
            ([{"sync": 1}, {"job": "A", "sync": 2}], "→ A 7.60–15.30"),
            ([{"job": ""}], "0.00–7.50 → 插镜 S01"))
    if topic == "handles":
        return cases(
            ([], "A · 余 0.25s"),
            ([{"sync": 6}], "A · 缺 0.10s"),
            ([{"sync": 5}], "A · 余 0.00s"),
            ([], "A · 缺", False),
            ([{}, {"job": "A"}], "A · 缺 7.50s"),
            ([{"job": ""}], "A · 未使用 8.00s"),
            ([{"voice": "OS", "sync": 0}], "A · 余 0.50s"),
            ([{}, {"sync": 4}], "B · 余 0.10s"))
    if topic == "spots":
        return cases(
            ([{"foley": "tap"}], "0.00–7.50 · FX · tap"),
            ([{"ambience": "rain"}], "AMB · rain"),
            ([], "DX/现场 · 客人甲 · Ini payung saya"),
            ([], "22.50–30.00 · DX", False),
            ([{}, {"voice": "设备", "sync": 0}], "7.50–15.00 · DX/设备"),
            ([{"foley": "  "}], "FX ·", False),
            ([{}, {}, {}, {"ambience": " street "}], "22.50–30.00 · AMB · street"),
            ([{"voice": "OS", "sync": 0}], "DX/OS · 客人甲"))
    if topic == "duck":
        return cases(
            ([], "BGM ↓ 0.00–22.75s"),
            ([{"lineIn": 1, "lineOut": 2}], "BGM ↓ 0.90–2.25s"),
            ([{"line": ""}], "BGM ↓ 7.40–22.75s"),
            ([{"line": ""}] * 3, "BGM ↓", False),
            ([{}, {}, {}, {"line": "Amir", "voice": "OS", "speaker": "A"}], "BGM ↓ 0.00–30.00s"),
            ([{"lineIn": 2, "lineOut": 1}], "BGM ↓ 0.00–22.75s"),
            ([{"lineOut": 7.3}, {"lineIn": 0.05}], "BGM ↓ 0.00–22.75s"),
            ([{"lineIn": "bad"}], "BGM ↓ 0.00–22.75s"))
    raise ValueError(topic)


def harness(topic, samples):
    view = {"firstframe": "still", "reference": "video", "blocking": "video"}.get(topic)
    render = (f"producer.prompts(p)[0][{view!r}]" if view else "producer.markdown(p, producer.audit(p))")
    return """        import json
        import producer
        cases = [
""" + "".join(f"            {row!r},\n" for row in samples) + """        ]
        for changes, phrase, *expected in cases:
            with self.subTest(changes=changes, phrase=phrase):
                p = json.loads((producer.HERE / 'example.json').read_bytes())
                for shot, delta in zip(p['shots'], changes):
                    shot.update(delta)
                output = """ + render + """
                self.assertEqual(phrase in output, expected[0] if expected else True)
"""



def probes(topic, seed):
    """Fresh, reproducible inputs. Expectations come from the fixtures, never a model."""
    import random
    rng = random.Random(f"{seed}/{topic}")
    samples = []
    for _ in range(64 if topic == "clock" else 8):
        word = f"cue{rng.randrange(10000, 99999)}"
        n = rng.randrange(1, 7)
        if topic == "clock":
            m, s = rng.randrange(100), rng.randrange(100)
            case = (f"00:{m:02}:{s:02},123", m >= 60 or s >= 60)
        elif topic == "source":
            case = (" " * n, True) if n % 2 else (word, False)
        elif topic == "blank":
            case = (word, True) if n % 2 else (word[3:], False)
        elif topic == "handset":
            case = (word + " IPHONE", True) if n % 2 else (word + "phone", False)
        elif topic == "payoff":
            case = ([{"plant": word}, {}, {"paysOff": word}], f"回收 {word} · S01 → S03")
        elif topic == "readthrough":
            case = ([{"action": word}], f"接 {word} · Ada nama")
        elif topic == "blocking":
            case = ([{"eyeline": word}], f"Eyeline: {word}.")
        elif topic == "reaction":
            case = ([{"sync": n}], f"S01 · 非对嘴 {7.5 - n:.2f}s")
        elif topic == "panels":
            case = ([{}, {"framing": word}], f"指认 · {word} ·")
        elif topic == "axis":
            tag = dict(axisSubject=word, screenDirection="left")
            case = ([tag, {"resetAxis": bool(n % 2)}, dict(tag, screenDirection="right")],
                    f"复核轴线 {word}", n % 2 == 0)
        elif topic == "firstframe":
            case = ([{"openingPose": word}], f"Initial pose: {word}.")
        elif topic == "reference":
            duplicate = n % 2 == 0
            case = ([{}, {"job": "A", "asset": "r0" if duplicate else "r2"}],
                    "Match reference image 2.", not duplicate)
        elif topic == "conform":
            case = ([{"sync": n}, {"job": "A"}], f"7.50–15.00 → A {7.5+n/10:.2f}–{15.25+n/10:.2f}")
        elif topic == "handles":
            sign = '缺' if n > 5 else '余'
            case = ([{"sync": n}], f"A · {sign} {abs(5-n)/10:.2f}s")
        elif topic == "spots":
            case = ([{"foley": word}], f"FX · {word}")
        elif topic == "duck":
            case = ([{"lineIn": n, "lineOut": n+0.5}], f"BGM ↓ {n-0.10:.2f}–{n+0.75:.2f}s")
        else:
            raise ValueError(topic)
        samples.append(case)
    return samples
