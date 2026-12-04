import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import snapshot  # noqa: E402
from snapshot import Record  # noqa: E402

NAMES = ("umit", "Ümit Biçici")
LOG = "\n".join([
    "@aaa\tumit\t2026-11-23 1 10",
    "",
    "12\t3\tsrc/Jobs/Planner.cs",
    "40\t0\tweb/src/app/list.component.ts",
    "7\t1\tweb/src/app/list.component.html",
    "-\t-\tdocs/diagram.png",
    "900\t0\tweb/node_modules/left-pad/index.ts",
    "5000\t0\tweb/package-lock.json",
    "@bbb\tSomeone Else\t2026-11-23 1 11",
    "",
    "99\t0\tsrc/Other.cs",
    "@ccc\tÜMİT BİÇİCİ\t2026-11-24 2 09",
    "",
    "3\t0\tREADME.md",
])


def record(sha, day="2026-11-23", weekday=1, hour=10, files=None, lines=0):
    return Record(sha, day, weekday, hour, files or {}, lines)


class LanguageTest(unittest.TestCase):
    def test_names_the_four_languages_by_extension(self):
        self.assertEqual(snapshot.language("src/Planner.cs"), "C#")
        self.assertEqual(snapshot.language("web/list.component.ts"), "TypeScript")
        self.assertEqual(snapshot.language("web/App.tsx"), "TypeScript")
        self.assertEqual(snapshot.language("Views/Index.cshtml"), "HTML")
        self.assertEqual(snapshot.language("web/theme.scss"), "SCSS")

    def test_everything_else_is_other(self):
        self.assertEqual(snapshot.language("appsettings.json"), "Other")
        self.assertEqual(snapshot.language("Dockerfile"), "Other")

    def test_generated_and_vendored_paths_are_not_counted(self):
        self.assertIsNone(snapshot.language("web/node_modules/left-pad/index.ts"))
        self.assertIsNone(snapshot.language("api/bin/Debug/Api.cs"))
        self.assertIsNone(snapshot.language("api/Migrations/20260101_Init.cs"))
        self.assertIsNone(snapshot.language("web/package-lock.json"))
        self.assertIsNone(snapshot.language("web/src/app.min.js"))
        self.assertIsNone(snapshot.language("Forms/Main.Designer.cs"))

    def test_a_renamed_file_is_counted_by_its_new_name(self):
        self.assertEqual(snapshot.language("src/{old => new}/Planner.cs"), "C#")
        self.assertEqual(snapshot.language("notes.txt => Planner.cs"), "C#")

    def test_a_file_renamed_inside_a_skipped_folder_is_still_not_counted(self):
        self.assertIsNone(snapshot.language("web/node_modules/{left => right}/index.ts"))
        self.assertIsNone(snapshot.language("api/{src => bin}/Api.cs"))
        self.assertEqual(snapshot.language("api/{bin => src}/Api.cs"), "C#")
        self.assertEqual(snapshot.language("web/{ => app}/list.ts"), "TypeScript")


class ParseLogTest(unittest.TestCase):
    def test_keeps_only_the_commits_of_the_named_author(self):
        self.assertEqual([r.sha for r in snapshot.parse_log(LOG, NAMES)], ["aaa", "ccc"])

    def test_a_name_matches_in_any_case(self):
        self.assertEqual([r.sha for r in snapshot.parse_log(LOG, ("UMIT",))], ["aaa"])

    def test_reads_the_day_weekday_and_hour(self):
        first = snapshot.parse_log(LOG, NAMES)[0]
        self.assertEqual((first.day, first.weekday, first.hour), ("2026-11-23", 1, 10))

    def test_counts_files_by_language_without_binary_or_skipped_ones(self):
        first = snapshot.parse_log(LOG, NAMES)[0]
        self.assertEqual(first.files, {"C#": 1, "TypeScript": 1, "HTML": 1})
        self.assertEqual(first.lines, 59)

    def test_a_log_without_file_lines_still_gives_the_commits(self):
        plain = "@aaa\tumit\t2026-11-23 1 10\n@ddd\tumit\t2026-11-25 3 14\n"
        self.assertEqual([(r.sha, r.files, r.lines) for r in snapshot.parse_log(plain, NAMES)], [("aaa", {}, 0), ("ddd", {}, 0)])

    def test_an_empty_log_gives_nothing(self):
        self.assertEqual(snapshot.parse_log("", NAMES), [])


class SummariseTest(unittest.TestCase):
    def test_adds_work_and_other_repositories_into_the_headline(self):
        work = [[record("a", "2026-11-23"), record("b", "2026-11-24")]]
        other = [[record("c", "2019-05-29")], [record("d", "2026-11-23")]]
        summary = snapshot.summarise(work, other)
        self.assertEqual((summary["commits"], summary["repositories"], summary["active_days"]), (4, 3, 3))

    def test_a_commit_found_in_two_repositories_counts_once(self):
        summary = snapshot.summarise([[record("a")], [record("a")]], [[record("a")]])
        self.assertEqual((summary["commits"], summary["repositories"]), (1, 1))

    def test_a_repository_without_my_commits_is_not_counted(self):
        self.assertEqual(snapshot.summarise([[record("a")], []], [[]])["repositories"], 1)

    def test_the_charts_and_lines_come_from_work_only(self):
        work = [[record("a", "2026-11-23", 1, 10, {"C#": 2}, 30)]]
        other = [[record("c", "2026-11-23", 1, 22, {"Other": 9}, 9000)]]
        section = snapshot.summarise(work, other)["work"]
        self.assertEqual(section["commits"], 1)
        self.assertEqual(section["lines_added"], 30)
        self.assertEqual(section["months"], [["2026-11", {"C#": 2}]])
        self.assertEqual(section["hours"], [[1, 10, 1]])

    def test_months_run_without_gaps_from_the_first_to_the_last(self):
        work = [[record("a", "2025-11-30", files={"C#": 1}), record("b", "2026-02-01", files={"TypeScript": 3})]]
        months = snapshot.summarise(work, [])["work"]["months"]
        self.assertEqual(months, [["2025-11", {"C#": 1}], ["2025-12", {}], ["2026-01", {}], ["2026-02", {"TypeScript": 3}]])

    def test_hours_are_summed_per_weekday_and_hour(self):
        work = [[record("a", weekday=3, hour=10), record("b", weekday=3, hour=10), record("c", weekday=1, hour=9)]]
        self.assertEqual(snapshot.summarise(work, [])["work"]["hours"], [[1, 9, 1], [3, 10, 2]])

    def test_since_is_the_month_of_the_first_work_commit(self):
        work = [[record("a", "2024-05-10"), record("b", "2026-12-04")]]
        self.assertEqual(snapshot.summarise(work, [[record("c", "2019-05-29")]])["work"]["since"], "2024-05")

    def test_no_work_at_all_is_an_empty_section(self):
        summary = snapshot.summarise([], [[record("c", "2019-05-29")]])
        self.assertEqual(summary["commits"], 1)
        self.assertEqual(summary["work"], {"since": None, "commits": 0, "lines_added": 0, "months": [], "hours": []})

    def test_the_summary_names_no_commit(self):
        text = json.dumps(snapshot.summarise([[record("deadbeef")]], []))
        self.assertNotIn("deadbeef", text)


def git(path, *args):
    env = dict(os.environ, GIT_AUTHOR_DATE="2026-11-23T10:15:00+03:00", GIT_COMMITTER_DATE="2026-11-23T10:15:00+03:00",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    subprocess.run(["git", "-C", path, *args], check=True, capture_output=True, env=env)


def make_repo(root, name, author, files, remote=None):
    path = os.path.join(root, name)
    os.makedirs(path)
    git(path, "init", "--quiet", "--initial-branch", "main")
    for file, content in files.items():
        os.makedirs(os.path.dirname(os.path.join(path, file)) or path, exist_ok=True)
        with open(os.path.join(path, file), "w") as f:
            f.write(content)
    git(path, "add", "--all")
    git(path, "-c", f"user.name={author}", "-c", "user.email=someone@example.com", "commit", "--quiet", "-m", "First")
    if remote:
        git(path, "remote", "add", "origin", remote)
    return path


class OnDiskTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def test_finds_repositories_below_a_root_but_not_inside_node_modules(self):
        make_repo(self.root, "Billing/api", "umit", {"a.cs": "x\n"})
        make_repo(self.root, "web", "umit", {"a.ts": "x\n"})
        make_repo(self.root, "web/node_modules/pkg", "umit", {"a.ts": "x\n"})
        found = [os.path.relpath(p, self.root) for p in snapshot.find_repos(self.root)]
        self.assertEqual(sorted(found), ["Billing/api", "web"])

    def test_reads_my_commits_from_a_repository(self):
        path = make_repo(self.root, "api", "umit", {"src/a.cs": "one\ntwo\n", "web/b.ts": "one\n"})
        records = snapshot.read_repo(path, NAMES, stat=True)
        self.assertEqual(len(records), 1)
        self.assertEqual((records[0].day, records[0].weekday, records[0].hour), ("2026-11-23", 1, 10))
        self.assertEqual((records[0].files, records[0].lines), ({"C#": 1, "TypeScript": 1}, 3))

    def test_other_people_s_commits_in_the_same_repository_are_left_out(self):
        path = make_repo(self.root, "api", "Someone Else", {"src/a.cs": "one\n"})
        with open(os.path.join(path, "src", "b.cs"), "w") as f:
            f.write("one\ntwo\n")
        git(path, "add", "--all")
        git(path, "-c", "user.name=Ümit Biçici", "-c", "user.email=someone@example.com", "commit", "--quiet", "-m", "Second")
        records = snapshot.read_repo(path, NAMES, stat=True)
        self.assertEqual([(r.files, r.lines) for r in records], [({"C#": 1}, 2)])

    def test_reads_only_the_commits_when_files_are_not_wanted(self):
        path = make_repo(self.root, "api", "umit", {"src/a.cs": "one\n"})
        records = snapshot.read_repo(path, NAMES, stat=False)
        self.assertEqual([(r.files, r.lines) for r in records], [({}, 0)])

    def test_a_folder_that_is_not_a_repository_gives_nothing(self):
        self.assertEqual(snapshot.read_repo(self.root, NAMES, stat=True), [])

    def test_the_command_writes_totals_and_tells_work_from_the_rest_by_its_remote(self):
        make_repo(self.root, "work/api", "umit", {"a.cs": "x\ny\n"}, remote="https://git.work.example/team/api.git")
        make_repo(self.root, "mine/game", "umit", {"b.ts": "x\n"}, remote="https://github.com/me/game.git")
        make_repo(self.root, "mine/theirs", "Someone Else", {"c.ts": "x\n"})
        out = os.path.join(self.root, "work.json")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = snapshot.main([self.root, "--work-remote", "git.work.example", "--out", out], names=NAMES)
        self.assertEqual(code, 0)
        self.assertEqual(said.getvalue(), "commits: 2 · repositories: 2 · active days: 1 · commits at work: 1\n")
        with open(out, encoding="utf-8") as f:
            text = f.read()
        summary = json.loads(text)
        self.assertEqual((summary["commits"], summary["repositories"], summary["active_days"]), (2, 2, 1))
        self.assertEqual(summary["work"]["commits"], 1)
        self.assertEqual(summary["work"]["months"], [["2026-11", {"C#": 1}]])
        for private in ("work.example", "api", "game", self.root):
            self.assertNotIn(private, text)

    def test_a_repository_given_by_address_is_fetched_and_adds_to_the_headline_only(self):
        make_repo(self.root, "here/api", "umit", {"a.cs": "x\n"}, remote="https://git.work.example/team/api.git")
        elsewhere = tempfile.TemporaryDirectory()
        self.addCleanup(elsewhere.cleanup)
        old = make_repo(elsewhere.name, "old", "Ümit Biçici", {"b.java": "x\n"})
        git(old, "-c", "user.name=umit", "-c", "user.email=someone@example.com", "commit", "--quiet", "--allow-empty", "-m", "Second")
        out = os.path.join(self.root, "work.json")
        with contextlib.redirect_stdout(io.StringIO()):
            snapshot.main([os.path.join(self.root, "here"), "--work-remote", "git.work.example", "--clone", old, "--out", out], names=NAMES)
        with open(out, encoding="utf-8") as f:
            summary = json.load(f)
        self.assertEqual((summary["commits"], summary["repositories"], summary["work"]["commits"]), (3, 2, 1))

    def test_an_address_that_cannot_be_fetched_is_reported_and_left_out(self):
        make_repo(self.root, "here/api", "umit", {"a.cs": "x\n"})
        out = os.path.join(self.root, "work.json")
        said = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
            code = snapshot.main([os.path.join(self.root, "here"), "--clone", os.path.join(self.root, "nothing-here"), "--out", out], names=NAMES)
        self.assertEqual(code, 0)
        self.assertIn("could not be fetched", said.getvalue())
        with open(out, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["commits"], 1)


if __name__ == "__main__":
    unittest.main()
