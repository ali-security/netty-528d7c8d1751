#!/usr/bin/env python3
# Prints an aggregate of every surefire/failsafe report produced by the build:
# per-module counts, a grand total, and every skipped test grouped by reason.
# A skip whose JUnit message is generic ("assumption is not true", an empty assumeThat message)
# is attributed to the assume/disable call that raised it: file:line plus that source line.
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict, defaultdict

reports_root = sys.argv[1] if len(sys.argv) > 1 else "."
source_root = sys.argv[2] if len(sys.argv) > 2 else "."
reports = sorted(glob.glob(os.path.join(reports_root, "**/target/surefire-reports/TEST-*.xml"), recursive=True)
                 + glob.glob(os.path.join(reports_root, "**/target/failsafe-reports/TEST-*.xml"), recursive=True))

GENERIC = re.compile(r"^(Assumption failed: )?(assumption is not (true|false)|assumption was not met due to: ?)$")
FRAME = re.compile(r"^\s*at ([\w.$]+)\.[\w$<>]+\(([\w$]+\.java):(\d+)\)")
SKIP_FRAMES = ("org.junit.", "org.opentest4j.", "org.hamcrest.", "org.assertj.", "java.", "jdk.", "sun.")
_src_cache = {}


def source_line(cls, fname, line):
    pkg = cls.split("$")[0].rsplit(".", 1)[0].replace(".", "/")
    key = (pkg, fname)
    if key not in _src_cache:
        hits = glob.glob(os.path.join(source_root, "**", "src", "*", "java", pkg, fname), recursive=True)
        _src_cache[key] = open(hits[0], encoding="utf-8", errors="replace").read().splitlines() if hits else None
    lines = _src_cache[key]
    if lines and 0 < line <= len(lines):
        return re.sub(r"\s+", " ", lines[line - 1].strip())[:110]
    return None


def reason_of(skip):
    text = (skip.text or "").strip()
    msg = (skip.get("message") or (text.splitlines()[0] if text else "") or "").strip()
    msg = re.sub(r"^org\.opentest4j\.TestAbortedException: ", "", msg)
    msg_lines = [l.strip() for l in msg.splitlines() if l.strip()]
    first = msg_lines[0] if msg_lines else ""
    if first and not GENERIC.match(first):
        return first[:170]
    # AssertJ assumeThat puts the detail on the following line(s)
    msg = " ".join(msg_lines)[:120]
    for raw in text.splitlines():
        m = FRAME.match(raw)
        if m and not m.group(1).startswith(SKIP_FRAMES):
            src = source_line(m.group(1), m.group(2), int(m.group(3)))
            where = "%s:%s" % (m.group(2), m.group(3))
            return "%s at %s%s" % (msg or "assumption failed", where, (" `%s`" % src) if src else "")
    return msg or "skipped without a message (@Disabled/@EnabledOn* condition or JUnit4 @Ignore)"


per_module = OrderedDict()
skipped = defaultdict(lambda: defaultdict(set))
skip_count = defaultdict(int)
failed = []
for path in reports:
    rel = os.path.relpath(path, reports_root)
    module = rel.split(os.sep + "target" + os.sep)[0].replace(os.sep, "/")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        continue
    counts = per_module.setdefault(module, [0, 0, 0, 0])
    for case in root.iter("testcase"):
        counts[0] += 1
        cls = case.get("classname", "?").rsplit(".", 1)[-1]
        name = case.get("name", "?")
        skip = case.find("skipped")
        if case.find("failure") is not None:
            counts[1] += 1
            failed.append("%s.%s" % (cls, name))
        elif case.find("error") is not None:
            counts[2] += 1
            failed.append("%s.%s" % (cls, name))
        elif skip is not None:
            counts[3] += 1
            # parameterized permutations ("{SSLEngineTestParam}[12]") collapse to the method name
            base = re.sub(r"[{\[(].*$", "", name) or name
            reason = reason_of(skip)
            skipped[reason][cls].add(base)
            skip_count[reason] += 1

print("=" * 72)
print("SEAL TEST SUMMARY (from %d surefire/failsafe report files)" % len(reports))
print("=" * 72)
total = [0, 0, 0, 0]
for module, c in per_module.items():
    print("%-45s tests=%d failures=%d errors=%d skipped=%d" % (module, c[0], c[1], c[2], c[3]))
    total = [a + b for a, b in zip(total, c)]
print("-" * 72)
print("TOTAL: Tests run: %d, Passed: %d, Failures: %d, Errors: %d, Skipped: %d"
      % (total[0], total[0] - total[1] - total[2] - total[3], total[1], total[2], total[3]))
if failed:
    print("FAILED TESTS: " + ", ".join(failed[:50]))
print("SKIPPED TESTS BY REASON (one line per reason; test methods named, parameter permutations collapsed):")
for reason, classes in sorted(skipped.items(), key=lambda kv: -skip_count[kv[0]]):
    names = "; ".join("%s[%s]" % (cls, ",".join(sorted(ms))) for cls, ms in sorted(classes.items()))
    if len(names) > 330:
        names = names[:330] + " ..."
    print("  SKIP x%d reason=\"%s\": %s" % (skip_count[reason], reason, names))
