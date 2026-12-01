"""Tests for skills/mentors/scripts/check_quotes.py. All text here is invented."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "skills", "mentors", "scripts", "check_quotes.py")
USAGE = "usage: check_quotes.py <skill folder> --text <folder of fetched text> [--min-words N] [--where]"
APART = "the text folder and the skill folder must be apart: neither may contain the other"
ODD = "odd number of quote marks on this line, so its quotations cannot be paired"

Q = "start with the slowest machine because every other step waits for it"
SOURCE = "Her advice was plain. " + Q + ". Then she moved on to the next bench.\n"


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cq-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.skill = os.path.join(self.tmp, "skill")
        self.text = os.path.join(self.tmp, "text")
        os.makedirs(self.skill)
        os.makedirs(self.text)

    def put(self, folder, rel, body):
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(body, bytes):
            data = body
        else:
            data = body.encode("utf-8")
        with open(path, "wb") as fh:
            fh.write(data)

    def skill_md(self, body, rel="SKILL.md"):
        self.put(self.skill, rel, body)

    def source(self, body=SOURCE, rel="s1.txt"):
        self.put(self.text, rel, body)

    def run_cq(self, *extra, args=None):
        argv = args if args is not None else [self.skill, "--text", self.text] + list(extra)
        p = subprocess.run([sys.executable, SCRIPT] + argv, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    def last(self, out):
        return out.rstrip("\n").split("\n")[-1]

    def found(self, skill_line, source=SOURCE, n=1):
        self.skill_md(skill_line + "\n")
        self.source(source)
        rc, out, _ = self.run_cq()
        self.assertEqual(self.last(out), "OK: %d quotations checked, 0 not found" % n, out)
        self.assertEqual(rc, 0)

    def not_found(self, skill_line, source=SOURCE, k=1, n=1):
        self.skill_md(skill_line + "\n")
        self.source(source)
        rc, out, _ = self.run_cq()
        self.assertEqual(self.last(out), "FAIL: %d of %d quotations not found" % (k, n), out)
        self.assertEqual(rc, 1)
        return out


class TestFound(Case):
    def test_same_words(self):
        self.found('She says "%s" here.' % Q)

    def test_curly_marks_in_skill(self):
        self.found('She says \u201c%s\u201d here.' % Q)

    def test_dash_kinds(self):
        for dash in ("-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015"):
            self.found('She says "one %s two %s three four five" here.' % (dash, dash),
                       "Note: one \u2013 two - three four five.\n")

    def test_spacing_and_line_break_in_source(self):
        self.found('She says "%s" here.' % Q,
                   "start with   the slowest\nmachine because every\n  other step waits for it\n")

    def test_letter_case(self):
        self.found('She says "%s" here.' % Q.upper())
        self.found('She says "%s" here.' % Q, SOURCE.upper())

    def test_apostrophe_kind(self):
        line = 'She says "the crew\u2019s board hangs by the door" here.'
        self.found(line, "Note the crew's board hangs by the door today.\n")
        self.found('She says "the crew\'s board hangs by the door" here.',
                   "Note the crew\u2019s board hangs by the door today.\n")

    def test_emphasis_marks_ignored(self):
        self.found('She says "start with the *slowest* machine first" here.',
                   "Then start with the slowest machine first.\n")

    def test_source_wraps_words_in_single_quotes(self):
        self.found('She says "%s" here.' % Q, "She told us: '" + Q + ".' Then left.\n")
        self.found('She says "%s" here.' % Q, "She told us: \u2018" + Q + ".\u2019 Then left.\n")

    def test_quotation_at_start_and_end_of_text(self):
        self.found('She says "%s" here.' % Q, Q)

    def test_second_occurrence_is_whole_word(self):
        self.found('She says "safe to run now please" here.',
                   "It is unsafe to run now please. Also: safe to run now please.\n")

    def test_two_quotations_both_found(self):
        self.found('"%s" and "the crew board hangs by the door"' % Q,
                   SOURCE + "The crew board hangs by the door.\n", n=2)

    def test_quotation_two_folders_deep_in_md_file(self):
        self.skill_md("# Title\n")
        self.skill_md('She says "%s" here.\n' % Q, "references/deep/notes.md")
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(self.last(out), "OK: 1 quotations checked, 0 not found")

    def test_source_in_nested_text_folder(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source(rel="a/b/s1.txt")
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 0, out)

    def test_non_utf8_bytes_do_not_crash(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.put(self.text, "s1.txt", b"\xff\xfe junk \xc3\x28 " + Q.encode() + b" \x80\n")
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 0, out)

    def test_no_md_file_checks_nothing(self):
        self.put(self.skill, "notes.txt", 'She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))


class TestNotFound(Case):
    def test_changed_word(self):
        changed = Q.replace("waits for", "needs")
        out = self.not_found('She says "%s" here.' % changed)
        self.assertIn('SKILL.md:1: not found word for word in the fetched text: "%s"' % changed[:60], out)

    def test_added_word_in_front(self):
        self.not_found('She says "always %s" here.' % Q)

    def test_changed_word_in_the_middle(self):
        self.not_found('She says "%s" here.' % Q.replace("slowest", "fastest"))

    def test_first_word_cut_partway(self):
        self.not_found('She says "safe to run now please" here.', "It is unsafe to run now please.\n")
        self.not_found('She says "tart with the slowest machine because" here.')

    def test_last_word_cut_partway(self):
        self.not_found('She says "%s" here.' % Q[:-1])
        self.not_found('She says "the crew\'s board hangs by the do" here.',
                       "the crew's board hangs by the door\n")

    def test_halves_in_two_text_files(self):
        self.skill_md('She says "start with the slowest machine because every other step waits for it" here.\n')
        self.source("start with the slowest machine because", "a.txt")
        self.source("every other step waits for it", "b.txt")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_empty_text_folder(self):
        self.skill_md('She says "%s" here.\n' % Q)
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_same_words_in_non_md_skill_file_not_read(self):
        self.put(self.skill, "notes.txt", 'She says "%s" here.\n' % Q.replace("slowest", "fastest"))
        self.skill_md("plain\n")
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_two_on_one_line_one_found(self):
        out = self.not_found('"%s" and "the crew board hangs by the door"' % Q, k=1, n=2)
        self.assertEqual(len([l for l in out.splitlines() if "not found word for word" in l]), 1)
        self.assertIn("SKILL.md:1:", out)

    def test_failure_line_names_relative_file_and_line(self):
        self.skill_md("intro\n\nShe says \"%s\" here.\n" % Q.replace("slowest", "fastest"), "references/a.md")
        self.skill_md("plain\n")
        self.source()
        rc, out, _ = self.run_cq()
        self.assertIn("references/a.md:3: not found word for word in the fetched text: ", out)
        self.assertEqual(out.splitlines()[-1], "FAIL: 1 of 1 quotations not found")

    def test_first_60_characters_only(self):
        words = " ".join("w%d" % i for i in range(40))
        out = self.not_found('See "%s" here.' % words)
        line = out.splitlines()[0]
        self.assertTrue(line.endswith(': "%s"' % words[:60]), line)


class TestNotQuotations(Case):
    def test_four_words_not_counted(self):
        self.skill_md('She says "the slowest machine first" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_five_words_counted(self):
        self.skill_md('She says "the very slowest machine first" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_backtick_span_removed(self):
        self.skill_md('Say `"never made up words in this span"` to the user.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_backtick_span_removed_before_pairing(self):
        # without the removal the mark inside the span makes three marks on the line
        self.found('She says "%s" here and `a " mark` too.' % Q)

    def test_fenced_block_skipped(self):
        for fence in ("```", "~~~", "````"):
            self.skill_md('Before\n%s\nShe says "never made up words in this fence" here.\n%s\nAfter\n'
                          % (fence, fence))
            self.source("nothing\n")
            rc, out, _ = self.run_cq()
            self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"), fence)

    def test_line_after_fence_is_read_again(self):
        self.skill_md('```\nx\n```\nShe says "never made up words after fence" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))
        self.assertIn("SKILL.md:4:", out)

class TestOddMarks(Case):
    def odd_lines(self, out):
        return [l for l in out.splitlines() if ODD in l]

    def test_stray_mark_before_real_quotation(self):
        self.skill_md('A pipe of 5" width and she says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(self.odd_lines(out), ["SKILL.md:1: " + ODD])
        self.assertEqual(rc, 1)
        self.assertEqual(self.last(out), "FAIL: 0 of 0 quotations not found, 1 lines with an unpaired quote mark")

    def test_pairs_of_an_odd_line_are_still_checked(self):
        self.skill_md('She says "%s" here and a pipe of 5" width.\n' % Q.replace("slowest", "fastest"))
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.odd_lines(out)), 1)
        self.assertEqual(len([l for l in out.splitlines() if "not found word for word" in l]), 1)

    def test_lone_mark_fails(self):
        self.skill_md('A pipe of 5" width sits by the saw and then the long bench.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 1)
        self.assertEqual(out.splitlines()[0], "SKILL.md:1: " + ODD)
        self.assertEqual(self.last(out), "FAIL: 0 of 0 quotations not found, 1 lines with an unpaired quote mark")

    def test_three_marks_fail(self):
        self.skill_md('She says "%s" and then a stray " mark.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.odd_lines(out)), 1)

    def test_quotation_split_over_two_lines(self):
        self.skill_md('She says "start with the slowest machine\nbecause every other step waits for it" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual(self.odd_lines(out), ["SKILL.md:1: " + ODD, "SKILL.md:2: " + ODD])
        self.assertEqual(rc, 1)
        self.assertEqual(self.last(out), "FAIL: 0 of 0 quotations not found, 2 lines with an unpaired quote mark")

    def test_stray_mark_inside_backtick_span_is_fine(self):
        self.found('She says "%s" here and `a " mark` too.' % Q)
        self.found('She says "%s" here and `` a " mark `` too.' % Q)

    def test_stray_mark_inside_fenced_block_is_fine(self):
        self.skill_md('```\nA pipe of 5" width\n```\nShe says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 1 quotations checked, 0 not found"))

    def test_four_marks_are_fine(self):
        self.found('She says "%s" and "the crew board hangs by the door" here.' % Q,
                   SOURCE + "The crew board hangs by the door.\n", n=2)
        self.skill_md('She says "one two" and "three four" here.\n')
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.odd_lines(out)), (0, []))

    def test_curly_marks_count(self):
        self.skill_md('A stray \u201c mark and she says \u201c%s\u201d here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, len(self.odd_lines(out))), (1, 1))
        self.skill_md('A stray \u201d mark here.\n')
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, len(self.odd_lines(out))), (1, 1))
        self.skill_md('She says \u201c%s\u201d and "the crew board hangs by the door" here.\n' % Q)
        self.source(SOURCE + "The crew board hangs by the door.\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 2 quotations checked, 0 not found"))

    def test_last_line_in_each_case(self):
        self.not_found('She says "%s" here.' % Q.replace("slowest", "fastest"))
        self.skill_md('A stray " mark here.\n')
        rc, out, _ = self.run_cq()
        self.assertEqual(self.last(out), "FAIL: 0 of 0 quotations not found, 1 lines with an unpaired quote mark")
        self.skill_md('She says "%s" here and a stray " mark.\n' % Q.replace("slowest", "fastest"))
        rc, out, _ = self.run_cq()
        self.assertEqual(self.last(out), "FAIL: 1 of 1 quotations not found, 1 lines with an unpaired quote mark")
        self.assertEqual(rc, 1)

    def test_odd_line_in_second_file_is_named_relative(self):
        self.skill_md("plain\n")
        self.skill_md('one " mark\n', "references/a.md")
        self.source()
        rc, out, _ = self.run_cq()
        self.assertIn("references/a.md:1: " + ODD, out)


class TestCodeSpans(Case):
    def test_double_backtick_span_not_counted(self):
        self.skill_md('Say ``"never made up words in this span"`` to the user.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_triple_backtick_span_on_one_line_not_counted(self):
        self.skill_md('Say ```"never made up words in this span"``` to the user.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_run_without_closing_run_stays_text(self):
        self.skill_md('Say `` and then "never made up words after it" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_run_of_other_length_does_not_close(self):
        self.skill_md('Say ``a ` "never made up words after it" ``` here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_single_backtick_span_inside_double_backtick_span(self):
        self.skill_md('Say `` a `b "never made up words in this span" c` d `` to "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual((rc, self.last(out)), (0, "OK: 1 quotations checked, 0 not found"))


class TestApart(Case):
    def refused(self, skill, text):
        rc, out, err = self.run_cq(args=[skill, "--text", text])
        self.assertEqual(rc, 2, out)
        self.assertEqual(out, "")
        self.assertEqual(err.splitlines(), [USAGE, APART])

    def test_same_folder(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.refused(self.skill, self.skill)

    def test_text_inside_skill(self):
        inner = os.path.join(self.skill, "text")
        os.makedirs(inner)
        self.refused(self.skill, inner)

    def test_skill_inside_text(self):
        inner = os.path.join(self.text, "skill")
        os.makedirs(inner)
        self.refused(inner, self.text)
        self.refused(inner, self.tmp)

    def test_library_root_as_text_folder(self):
        self.refused(self.skill, self.tmp)

    def test_same_through_symbolic_link_and_dotdot(self):
        link = os.path.join(self.tmp, "link")
        os.symlink(self.skill, link)
        self.refused(self.skill, link)
        self.refused(link, self.skill)
        self.refused(self.skill, os.path.join(self.skill, "..", "skill"))
        inner = os.path.join(self.skill, "text")
        os.makedirs(inner)
        link2 = os.path.join(self.tmp, "link2")
        os.symlink(inner, link2)
        self.refused(self.skill, link2)

    def test_siblings_pass(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 0, out)

    def test_names_sharing_a_prefix_pass(self):
        skill = os.path.join(self.tmp, "lib", "skill")
        text = os.path.join(self.tmp, "lib", "skill-text")
        os.makedirs(skill)
        os.makedirs(text)
        self.put(skill, "SKILL.md", 'She says "%s" here.\n' % Q)
        self.put(text, "s1.txt", SOURCE)
        rc, out, err = self.run_cq(args=[skill, "--text", text])
        self.assertEqual((rc, self.last(out)), (0, "OK: 1 quotations checked, 0 not found"), err)


class TestWhere(Case):
    def test_one_quotation_one_file(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq("--where")
        self.assertEqual(out.splitlines(), ["SKILL.md:1: found in s1.txt", "OK: 1 quotations checked, 0 not found"])
        self.assertEqual(rc, 0)

    def test_three_files_first_in_sorted_order(self):
        self.skill_md('She says "%s" here.\n' % Q)
        for name in ("c.txt", "a.txt", "b.txt"):
            self.source(rel=name)
        rc, out, _ = self.run_cq("--where")
        self.assertEqual(out.splitlines()[0], "SKILL.md:1: found in a.txt (+2 more)")

    def test_path_relative_to_text_folder_with_spaces(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source(rel="sub dir/my page.md")
        rc, out, _ = self.run_cq("--where")
        self.assertEqual(out.splitlines()[0], "SKILL.md:1: found in sub dir/my page.md")

    def test_not_found_prints_no_found_line(self):
        self.skill_md('She says "%s" here.\n' % Q.replace("slowest", "fastest"))
        self.source()
        rc, out, _ = self.run_cq("--where")
        self.assertNotIn("found in", out)
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))

    def test_mixed_lines_and_last_line(self):
        self.skill_md('She says "%s" here.\nand "the crew board hangs by the door" there.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq("--where")
        lines = out.splitlines()
        self.assertEqual(lines[0], "SKILL.md:1: found in s1.txt")
        self.assertEqual(len([l for l in lines if ": found in " in l]), 1)
        self.assertEqual(lines[-1], "FAIL: 1 of 2 quotations not found")

    def test_output_without_option_is_unchanged(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq()
        self.assertEqual(out, "OK: 1 quotations checked, 0 not found\n")
        self.skill_md('She says "%s" here.\n' % Q.replace("slowest", "fastest"))
        rc, out, _ = self.run_cq()
        self.assertEqual(out, 'SKILL.md:1: not found word for word in the fetched text: "%s"\n'
                              'FAIL: 1 of 1 quotations not found\n' % Q.replace("slowest", "fastest")[:60])

    def test_twice_is_a_usage_error(self):
        self.skill_md("x\n")
        self.source()
        rc, out, err = self.run_cq("--where", "--where")
        self.assertEqual(rc, 2)
        self.assertEqual((out + err).strip(), USAGE)

    def test_where_with_a_value_is_a_usage_error(self):
        self.skill_md("x\n")
        rc, out, err = self.run_cq("--where", "now")
        self.assertEqual(rc, 2)

    def test_before_the_skill_folder(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq(args=["--where", self.skill, "--text", self.text])
        self.assertEqual((rc, out.splitlines()[0]), (0, "SKILL.md:1: found in s1.txt"))


class TestOptionsAndExit(Case):
    def test_min_words_3_counts_three_word_span(self):
        self.skill_md('She says "the slowest machine" here.\n')
        self.source("nothing\n")
        rc, out, _ = self.run_cq("--min-words", "3")
        self.assertEqual((rc, self.last(out)), (1, "FAIL: 1 of 1 quotations not found"))
        rc, out, _ = self.run_cq()
        self.assertEqual(rc, 0)

    def test_min_words_larger_skips(self):
        self.skill_md('She says "%s" here.\n' % Q.replace("slowest", "fastest"))
        self.source()
        rc, out, _ = self.run_cq("--min-words", "50")
        self.assertEqual((rc, self.last(out)), (0, "OK: 0 quotations checked, 0 not found"))

    def test_min_words_bad_values_are_usage_errors(self):
        self.skill_md("x\n")
        self.source()
        for bad in ("0", "x", "-1", "3.5", "", "1e1"):
            rc, out, err = self.run_cq("--min-words", bad)
            self.assertEqual(rc, 2, bad)
            self.assertIn(USAGE, out + err)

    def test_min_words_without_value(self):
        self.skill_md("x\n")
        rc, out, err = self.run_cq(args=[self.skill, "--text", self.text, "--min-words"])
        self.assertEqual(rc, 2)
        self.assertIn(USAGE, out + err)

    def test_no_arguments(self):
        rc, out, err = self.run_cq(args=[])
        self.assertEqual(rc, 2)
        self.assertEqual((out + err).strip(), USAGE)

    def test_missing_text_option(self):
        rc, out, err = self.run_cq(args=[self.skill])
        self.assertEqual(rc, 2)
        self.assertIn(USAGE, out + err)

    def test_missing_skill_folder(self):
        rc, out, err = self.run_cq(args=[os.path.join(self.tmp, "nope"), "--text", self.text])
        self.assertEqual(rc, 2)
        self.assertIn(USAGE, out + err)

    def test_missing_text_folder(self):
        rc, out, err = self.run_cq(args=[self.skill, "--text", os.path.join(self.tmp, "nope")])
        self.assertEqual(rc, 2)
        self.assertIn(USAGE, out + err)

    def test_text_folder_given_as_a_file(self):
        self.source()
        rc, out, err = self.run_cq(args=[self.skill, "--text", os.path.join(self.text, "s1.txt")])
        self.assertEqual(rc, 2)
        self.assertIn(USAGE, out + err)

    def test_skill_folder_given_as_a_file(self):
        self.skill_md("x\n")
        rc, out, err = self.run_cq(args=[os.path.join(self.skill, "SKILL.md"), "--text", self.text])
        self.assertEqual(rc, 2)

    def test_unknown_option_and_extra_argument(self):
        for extra in (["--other"], ["extra"], ["--min-words", "3", "--min-words", "4"]):
            rc, out, err = self.run_cq(args=[self.skill, "--text", self.text] + extra)
            self.assertEqual(rc, 2, extra)

    def test_option_order_free(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        rc, out, _ = self.run_cq(args=["--text", self.text, "--min-words", "5", self.skill])
        self.assertEqual((rc, self.last(out)), (0, "OK: 1 quotations checked, 0 not found"))

    def test_writes_nothing(self):
        self.skill_md('She says "%s" here.\n' % Q)
        self.source()
        before = sorted(os.walk(self.tmp))
        self.run_cq()
        self.assertEqual(before, sorted(os.walk(self.tmp)))


if __name__ == "__main__":
    unittest.main()
