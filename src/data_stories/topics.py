"""The topics of the Federal Data Stories Buttondown list.

`tag` is the Buttondown tag name, exactly; the sign-up form sends it and the pipelines put it in each post's
front matter. `description` is the tag's public_description in Buttondown (GET /v1/tags), copied here so the
build needs no API key. If a description changes in Buttondown, change it here too.

A topic is either hosted here (`slug` set: its editions come from posts/<slug>/ in `repo`) or has its own site
(`site` set), which the home page links to along with its feed, if it has one.

`cadence` says what a post's `week` date is: "weekly" (the Monday the week starts) or "monthly" (the first of the
month the edition is about).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    tag: str
    description: str
    slug: str | None = None          # hosted here
    repo: str | None = None          # GitHub repo whose posts/<slug>/ holds the editions
    site: str | None = None          # its own site
    feed: str | None = None          # its own site's RSS feed
    extra: tuple[tuple[str, str], ...] = ()   # other links: (text, url)
    cadence: str = "weekly"          # "weekly": week is a Monday; "monthly": week is the 1st of the month

    @property
    def hosted(self) -> bool:
        return self.slug is not None


USAJOBS = "abigailhaddad/usajobs-weekly"
TRACKER = "abigailhaddad/tracker-weekly"
OPM = "abigailhaddad/opm_ehri_data-1"
EEOC = "abigailhaddad/eeoc-digest"   # public since 2026-11-28; deploy still reads it with its read-only deploy key
CBA = "abigailhaddad/opm-cba-archive"
BAFFLING = "abigailhaddad/baffling-rfps"   # topic off the hub 2026-11-28: collection is off (cost); its entry is in git history
OIRA = "abigailhaddad/oira-meetings"
DOD = "abigailhaddad/dod"
USASPENDING = "abigailhaddad/usaspending"
BOARDS = "abigailhaddad/boards-weekly"
SF133 = "abigailhaddad/sf133-budget-execution"
FR = "abigailhaddad/federal-register"
CONGRESS_AI = "abigailhaddad/congress-ai-weekly"

TOPICS: tuple[Topic, ...] = (
    Topic("J&A digest",
          "The documents agencies post on SAM.gov when they award a contract without full competition, every "
          "day.",
          site="https://woah-jas.abigailhaddad.com/", feed="https://woah-jas.abigailhaddad.com/feed.xml"),
    Topic("RFP Watch",
          "Each week's new federal services and construction solicitations and sources-sought notices, with a "
          "few picked out.",
          site="https://rfp-watch.abigailhaddad.com/", feed="https://rfp-watch.abigailhaddad.com/feed.xml"),
    Topic("OPM data releases",
          "OPM's monthly workforce data (hires, departures, headcount) and which agencies changed most. Sent "
          "when OPM releases it.",
          slug="opm", repo=OPM, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/impactproject/opm-ehri-data"),
                 ("Release log", "https://github.com/Impact-Map/opm_ehri_data/issues?q=is%3Aissue+%22EHRI+Data+Update%22+in%3Atitle"),)),
    Topic("Regulations.gov weekly",
          "The regulations.gov dockets getting the most comments this week, plus new dockets, sudden jumps and "
          "comment periods about to close.",
          site="https://reg-comments-weekly.abigailhaddad.com/",
          feed="https://reg-comments-weekly.abigailhaddad.com/feed.xml"),
    Topic("OTA Watch",
          "Other Transaction awards that showed up in FPDS this week, with a few picked out.",
          site="https://ota-watch.abigailhaddad.com/", feed="https://ota-watch.abigailhaddad.com/feed.xml"),
    Topic("Senior tech jobs",
          "Job postings at GS-15 and up, or on senior pay plans, in IT, computer science and engineering, data "
          "science and operations research.",
          slug="senior-tech", repo=USAJOBS),
    Topic("Schedule Policy/Career jobs",
          "Job postings in Schedule Policy/Career, the at-will category.",
          slug="spc", repo=USAJOBS),
    Topic("Weird jobs",
          "Job postings in occupations that had fewer than 10 postings on USAJobs in the past year.",
          slug="weird", repo=USAJOBS),
    Topic("Blink-and-you-missed-it jobs",
          "GS-14-and-up job postings that were open a day or less, including ones that closed early.",
          slug="short", repo=USAJOBS),
    Topic("Still Not Plain Language Job Titles",
          "The week's least plain-language federal job titles, and what they'd be in plain language.",
          slug="titles", repo=USAJOBS),
    Topic("Worst-edited job postings",
          "The job postings with the most copyediting errors, with each error quoted.",
          slug="edits", repo=USAJOBS),
    Topic("Jones Act",
          "New Jones Act bills, actions and Congressional Record mentions, from the "
          "legislative issue tracker. Sent only in weeks when something happens.",
          slug="jones-act", repo=TRACKER),
    Topic("Paperwork Reduction Act",
          "New Paperwork Reduction Act bills, actions and Congressional Record mentions, from the "
          "legislative issue tracker. Sent only in weeks when something happens.",
          slug="pra", repo=TRACKER),
    Topic("EEOC decisions",
          "Federal-sector EEOC appeals decisions where the Commission found discrimination or changed the "
          "outcome, with a quote from each.",
          slug="eeoc", repo=EEOC,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/eeoc-appellate-decisions"),)),
    Topic("Federal union contracts",
          "Changes to OPM's database of federal union contracts: contracts added or removed, new expiration "
          "dates and other edits, and changes to the archive's termination flags.",
          slug="cba", repo=CBA,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/opm-cba-agreements"),
                 ("Archive", "https://github.com/abigailhaddad/opm-cba-archive"),)),
    Topic("OIRA meetings",
          "Who met with OIRA about which rules, from EO 12866 meetings newly posted on reginfo.gov, with their "
          "handouts.",
          slug="oira", repo=OIRA,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/oira-eo12866-meetings"),)),
    Topic("USAspending awards",
          "New contract and grant money in each month's USAspending award archive, the biggest new awards, and "
          "the agencies that moved most.",
          slug="usaspending", repo=USASPENDING, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/usaspending-bulk-awards"),)),
    Topic("DoD contract announcements",
          "The biggest Defense Department contract awards from war.gov's daily announcements, plus companies "
          "new to them, withdrawn awards and sole-source awards.",
          slug="dod", repo=DOD,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/dod-daily-contracts"),
                 ("Search every award", "https://dod-daily-contracts.abigailhaddad.com"),)),
    Topic("Board decisions this week",
          "New decisions from MSPB, FLRA, NLRB, CBCA, the Labor Department's ARB and the HHS Departmental "
          "Appeals Board.",
          slug="boards", repo=BOARDS),
    Topic("Federal budget execution (SF-133)",
          "The federal accounts whose spending commitments, payments and unspent balances moved most in OMB's "
          "latest monthly SF-133 reports.",
          slug="sf133", repo=SF133, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/sf133-budget-execution"),
                 ("Browse accounts", "https://sf133-budget-execution.abigailhaddad.com"),)),
    Topic("AI safety in the Federal Register",
          "Federal Register rules and notices on AI, chip export controls, the CHIPS Act, AI data centers, "
          "critical-infrastructure cybersecurity, and AI-enabled bio risk and autonomy, each with a sentence on "
          "what it does.",
          slug="fr-ai", repo=FR,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/federal-register"),)),
    Topic("AI safety in Congress",
          "Bills, hearings and floor speeches that might touch AI safety, including chips, cybersecurity, "
          "biosecurity and deepfakes. Sent only in weeks when something happens.",
          slug="congress-ai", repo=CONGRESS_AI),
    Topic("Federal workforce in Congress",
          "Bills, hearings and floor speeches that would change the federal civilian workforce: hiring, "
          "Schedule F, pay, benefits, telework, probation, RIFs. Sent only in weeks when something happens.",
          slug="congress-workforce", repo=CONGRESS_AI),
)

HOSTED = {t.slug: t for t in TOPICS if t.hosted}
