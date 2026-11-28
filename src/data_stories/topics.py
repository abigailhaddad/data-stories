"""The thirteen topics of the Federal Data Stories Buttondown list.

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
          "Daily: new justifications and approvals for non-competitive contracts posted on SAM.gov.",
          site="https://woah-jas.abigailhaddad.com/", feed="https://woah-jas.abigailhaddad.com/feed.xml"),
    Topic("RFP Watch",
          "Weekly: federal services and construction solicitations and sources-sought notices, with a few picked out.",
          site="https://rfp-watch.abigailhaddad.com/", feed="https://rfp-watch.abigailhaddad.com/feed.xml"),
    Topic("OPM data releases",
          "Monthly, when OPM releases it: new federal workforce data on hires, departures and headcount, with the "
          "biggest changes by agency.",
          slug="opm", repo=OPM, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/impactproject/opm-ehri-data"),
                 ("Release log", "https://github.com/Impact-Map/opm_ehri_data/issues?q=is%3Aissue+%22EHRI+Data+Update%22+in%3Atitle"),)),
    Topic("Regulations.gov weekly",
          "Weekly: the regulations.gov dockets drawing the most comments, new dockets, sudden jumps, and comment "
          "periods about to close.",
          site="https://reg-comments-weekly.abigailhaddad.com/",
          feed="https://reg-comments-weekly.abigailhaddad.com/feed.xml"),
    Topic("OTA Watch",
          "Weekly: federal Other Transaction award records newly public in FPDS, with a few picked out.",
          site="https://ota-watch.abigailhaddad.com/", feed="https://ota-watch.abigailhaddad.com/feed.xml"),
    Topic("Senior tech jobs",
          "Weekly: federal job postings at GS-15 or equivalent and up, or on senior pay plans, in IT, computer "
          "science, computer engineering, data science and operations research.",
          slug="senior-tech", repo=USAJOBS),
    Topic("Schedule Policy/Career jobs",
          "Weekly: federal job postings placed in Schedule Policy/Career, the at-will category.",
          slug="spc", repo=USAJOBS),
    Topic("Weird jobs",
          "Weekly: federal job postings in occupations with fewer than 10 postings on USAJobs in the past year.",
          slug="weird", repo=USAJOBS),
    Topic("Blink-and-you-missed-it jobs",
          "Weekly: GS-14 and up federal job postings that were open for 1 day or less, including ones that "
          "closed early.",
          slug="short", repo=USAJOBS),
    Topic("Still Not Plain Language Job Titles",
          "Weekly: the least plain-language federal job titles of the week, each with a plainer version.",
          slug="titles", repo=USAJOBS),
    Topic("Worst-edited job postings",
          "Weekly: the federal job postings with the most copyediting errors, each error quoted from the posting.",
          slug="edits", repo=USAJOBS),
    Topic("Jones Act",
          "Weekly, when something happens: new bills, actions and Congressional Record mentions touching the Jones "
          "Act, from the legislative issue tracker.",
          slug="jones-act", repo=TRACKER),
    Topic("Paperwork Reduction Act",
          "Weekly, when something happens: new bills, actions and Congressional Record mentions touching the "
          "Paperwork Reduction Act, from the legislative issue tracker.",
          slug="pra", repo=TRACKER),
    Topic("EEOC decisions",
          "Weekly, when EEOC posts them: federal-sector appeals decisions where the Commission found discrimination "
          "or changed the result, each with a quote from the decision.",
          slug="eeoc", repo=EEOC,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/eeoc-appellate-decisions"),)),
    Topic("Federal union contracts",
          "Weekly, when something changes: federal union contracts added to or removed from OPM's database, changed "
          "expiration dates and other fields, and changes to this archive's termination flags.",
          slug="cba", repo=CBA,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/opm-cba-agreements"),
                 ("Archive", "https://github.com/abigailhaddad/opm-cba-archive"),)),
    Topic("OIRA meetings",
          "Weekly: EO 12866 meetings newly posted on reginfo.gov, who met with OIRA about which rules, and their "
          "handouts.",
          slug="oira", repo=OIRA,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/oira-eo12866-meetings"),)),
    Topic("USAspending awards",
          "Monthly, when USAspending republishes its award archive: new federal contract and grant obligations, the "
          "biggest new awards, and the agencies with the biggest changes.",
          slug="usaspending", repo=USASPENDING, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/usaspending-bulk-awards"),)),
    Topic("DoD contract announcements",
          "Weekly: the largest Defense Department contract awards announced on war.gov, companies new to the "
          "announcements, withdrawn awards and sole-source awards.",
          slug="dod", repo=DOD,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/dod-daily-contracts"),
                 ("Search every award", "https://dod-daily-contracts.abigailhaddad.com"),)),
    Topic("Board decisions this week",
          "Weekly: new decisions from federal boards (MSPB, FLRA, NLRB, CBCA, the Labor Department ARB and the HHS "
          "Departmental Appeals Board), with links.",
          slug="boards", repo=BOARDS),
    Topic("Federal budget execution (SF-133)",
          "Monthly, when OMB posts a new month: the federal accounts whose spending commitments, payments and unspent "
          "balances moved most, from the SF-133 budget execution reports.",
          slug="sf133", repo=SF133, cadence="monthly",
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/sf133-budget-execution"),
                 ("Browse accounts", "https://sf133-budget-execution.abigailhaddad.com"),)),
    Topic("AI safety in the Federal Register",
          "Weekly: Federal Register rules, proposals and notices on AI, chip export controls and the CHIPS Act, AI data "
          "centers, critical-infrastructure cybersecurity, AI-enabled bio risk and autonomy, each with a sentence on "
          "what it does.",
          slug="fr-ai", repo=FR,
          extra=(("Data", "https://huggingface.co/datasets/abigailhaddad/federal-register"),)),
    Topic("AI safety in Congress",
          "Weekly, when something happens: bills, hearings and floor remarks in Congress that might touch AI safety, "
          "from AI and chips to cybersecurity, biosecurity and deepfakes, each with a sentence on what it does.",
          slug="congress-ai", repo=CONGRESS_AI),
    Topic("Federal workforce in Congress",
          "Weekly, when something happens: bills, hearings and floor remarks in Congress that change the federal "
          "civilian workforce, from hiring authorities and Schedule F to pay, benefits, telework, probation and RIFs.",
          slug="congress-workforce", repo=CONGRESS_AI),
)

HOSTED = {t.slug: t for t in TOPICS if t.hosted}
