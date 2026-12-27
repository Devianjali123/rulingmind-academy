"""The section library: every kind of section a page can contain.

Each ``SectionType`` lists its editable fields and its layouts. A layout is
one of the designs that already exist on the website (for example the
homepage "Value cards" or the About page "Feature tiles"); the design itself
is website code, the choice between designs is data (``settings.layout``).

What is data and what is design: headings, text, labels, links, buttons,
content icons, images and large decorative numbers are data. Arrows, ticks,
lines and backgrounds belong to the layout.

Shared academic facts (programme, class, board and subject names) come from
the academic records through references. Cards that use a reference still
have their own text, icon, image, link, order and visibility.
"""

from __future__ import annotations

from dataclasses import dataclass

from .fields import (
    PATTERNS,
    Bool,
    Choice,
    Field,
    Group,
    Href,
    Icon,
    Image,
    Items,
    Link,
    Ref,
    RichText,
    Text,
)
from .form_wording import FORM, FORM_TEXT


@dataclass(frozen=True)
class Layout:
    key: str
    label: str
    kinds: tuple[str, ...] | None = None  # page kinds allowed (None = every kind)


@dataclass(frozen=True)
class SectionType:
    key: str
    label: str
    description: str
    fields: tuple[tuple[str, Field], ...]
    layouts: tuple[Layout, ...]
    unique: bool = False  # at most once per page
    kinds: tuple[str, ...] | None = None  # page kinds allowed (None = every kind)
    locked: bool = False  # structure fixed in code; wording editable

    @property
    def schema(self) -> Group:
        return Group(self.label, fields=self.fields)

    def layouts_for(self, page_kind: str) -> tuple[str, ...]:
        """Allowed layout keys; the first one is the default."""
        return tuple(
            layout.key for layout in self.layouts if not layout.kinds or page_kind in layout.kinds
        )

    def describe(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "description": self.description,
            "unique": self.unique,
            "pageKinds": list(self.kinds) if self.kinds else None,
            "locked": self.locked,
            "layouts": [
                {
                    "key": layout.key,
                    "label": layout.label,
                    "pageKinds": list(layout.kinds) if layout.kinds else None,
                }
                for layout in self.layouts
            ],
            # A form's field list (FM-1) is checked with the content but never shown in
            # the page editor: only a Super Admin changes it, on the Forms screen.
            "fields": [
                field for field in self.schema.describe()["fields"] if field["kind"] != "formFields"
            ],
        }


# --- shared field groups ------------------------------------------------------


def eyebrow():
    return ("eyebrow", Text("Small label above the heading", max_length=80))


def heading(required=False):
    return ("heading", Text("Heading", required, max_length=160))


def intro():
    return ("intro", Text("Introduction", max_length=600, multiline=True))


def more_link(label="Section link or button"):
    return ("moreLink", Link(label))


def card_image():
    return ("image", Image("Card image", help="Optional. Leave empty for no image."))


def accent():
    return (
        "accent",
        Text("Large decorative text", max_length=8, help="For example 10. Leave empty for none."),
    )


def awaiting_label(label='Label for items that are "awaiting"'):
    return ("awaitingLabel", Text(label, max_length=60))


def status(label="Status"):
    return (
        "status",
        Choice(label, choices=("none", "confirmed", "awaiting"), default_value="none"),
    )


def disclaimer():
    return ("disclaimer", Text("Independence note", max_length=600, multiline=True))


def tags():
    return (
        ("tagsLabel", Text("Description of the tags for screen readers", max_length=60)),
        (
            "tags",
            Items(
                "Tags",
                fields=(("text", Text("Text", True, max_length=60)),),
                max_items=8,
                item_label="Tag",
            ),
        ),
    )


def link_items(label="Buttons", max_items=4):
    return Items(
        label,
        fields=(
            ("label", Text("Button text", True, max_length=60)),
            ("href", Href("Link address", True)),
            ("newTab", Bool("Open in a new tab")),
        ),
        max_items=max_items,
        item_label="Button",
    )


def fact_items():
    return Items(
        "Facts",
        fields=(
            ("icon", Icon()),
            ("label", Text("Label", True, max_length=60)),
            ("value", Text("Value", True, max_length=200)),
            status(),
        ),
        item_label="Fact",
    )


def programme_bands():
    """The programme headings that group the classes."""
    return Items(
        "Programmes",
        fields=(
            ("programme", Ref("Programme", True, target="programme")),
            ("rangeLabel", Text("Class range", max_length=60, help="For example Classes 6–8.")),
            ("icon", Icon()),
            ("text", Text("Text", max_length=600, multiline=True)),
            ("link", Link("Link")),
            card_image(),
        ),
        max_items=6,
        item_label="Programme",
    )


def class_items():
    """One entry per class: all seven have exactly the same fields."""
    return Items(
        "Classes",
        fields=(
            ("classLevel", Ref("Class", True, target="class")),
            ("text", Text("Text", max_length=300)),
            ("link", Link("Link")),
            card_image(),
        ),
        max_items=7,
        item_label="Class",
    )


# --- section types --------------------------------------------------------------

TYPES: tuple[SectionType, ...] = (
    SectionType(
        "hero",
        "Page banner",
        "The large banner at the top of the page. Always first.",
        (
            eyebrow(),
            ("title", Text("Title", True, max_length=160)),
            intro(),
            ("image", Image("Artwork")),
            ("icon", Icon("Icon in the artwork")),
            ("artworkLabel", Text("Text in the artwork", max_length=40)),
            accent(),
            ("pattern", Choice("Background pattern", choices=PATTERNS, default_value="grid")),
            (
                "highlights",
                Items(
                    "Highlight chips",
                    fields=(("text", Text("Text", True, max_length=80)),),
                    max_items=6,
                    item_label="Chip",
                ),
            ),
            ("links", link_items()),
            ("showPortalButton", Bool("Show the Student Login button")),
            ("classStripLabel", Text("Label above the class links", max_length=80)),
        ),
        layouts=(
            Layout("home", "Homepage banner", ("home",)),
            Layout("class", "Class number artwork", ("class",)),
            Layout("board", "Board artwork", ("board",)),
            Layout("legal", "Document icon", ("legal",)),
            Layout("artwork", "Illustration"),
        ),
        unique=True,
    ),
    SectionType(
        "cta_band",
        "Call to action",
        "A closing band with buttons and the optional Student Login panel.",
        (
            ("icon", Icon()),
            eyebrow(),
            heading(True),
            ("text", Text("Text", max_length=600, multiline=True)),
            ("links", link_items()),
            ("showPortal", Bool("Show the Student Login panel")),
            ("portalText", Text("Student Login panel text", max_length=300, multiline=True)),
        ),
        layouts=(Layout("band", "Full-width band"), Layout("centred-card", "Centred card")),
    ),
    SectionType(
        "card_grid",
        "Cards",
        "A group of cards, each with an optional icon, image, title, text and link.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("columns", Choice("Columns", choices=("auto", "2", "3", "4"), default_value="auto")),
            (
                "cards",
                Items(
                    "Cards",
                    fields=(
                        ("icon", Icon()),
                        ("title", Text("Title", True, max_length=120)),
                        ("text", Text("Text", max_length=600, multiline=True)),
                        ("link", Link("Card link")),
                        card_image(),
                        accent(),
                    ),
                    item_label="Card",
                ),
            ),
            ("note", Text("Note below the cards", max_length=300)),
            more_link(),
        ),
        layouts=(
            Layout("cards", "Simple cards"),
            Layout("value-cards", "Value cards"),
            Layout("numbered-panel", "Numbered panel"),
            Layout("initials", "Cards with large initials"),
            Layout("feature-tiles", "Feature tiles"),
            Layout("icon-rows", "Icon rows"),
            Layout("link-rows", "Link rows"),
            Layout("badges", "Badges on navy"),
            Layout("portal-highlight", "Cards with the portal highlighted"),
        ),
    ),
    SectionType(
        "fact_list",
        "Key facts",
        "A heading, a short statement and a list of label/value facts.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("statement", Text("Statement", max_length=800, multiline=True)),
            (
                "icons",
                Items(
                    "Icons beside the text",
                    fields=(("icon", Icon(required=True)),),
                    max_items=6,
                    item_label="Icon",
                ),
            ),
            ("factsHeading", Text("Heading above the facts", max_length=120)),
            ("facts", fact_items()),
            ("confirmedLabel", Text('Label for items that are "confirmed"', max_length=60)),
            awaiting_label(),
            accent(),
            ("accentLabel", Text("Text under the decorative text", max_length=60)),
        ),
        layouts=(
            Layout("statement", "Statement and fact list"),
            Layout("panel", "Text and navy panel"),
            Layout("status-board", "Confirmed and awaiting columns"),
            Layout("graph-paper", "Graph-paper tiles"),
            Layout("orbit", "Facts around a centre"),
        ),
    ),
    SectionType(
        "text_block",
        "Text",
        "A heading with formatted text (bold, italic, links and lists).",
        (
            ("icon", Icon()),
            eyebrow(),
            heading(),
            ("body", RichText("Text")),
            ("image", Image("Image", help="Optional. Leave empty for no image.")),
            more_link(),
        ),
        layouts=(
            Layout("simple", "Simple text"),
            Layout("centred", "Centred with icon"),
            Layout("inline-note", "One-line note with link"),
        ),
    ),
    SectionType(
        "pending_notice",
        "Awaiting approval notice",
        "Says that information will be published after approval.",
        (
            ("label", Text("Status label", max_length=60)),
            ("title", Text("Title", True, max_length=160)),
            ("text", Text("Text", True, max_length=600, multiline=True)),
            ("icon", Icon()),
            ("note", Text("Extra note", max_length=600, multiline=True)),
            ("noteIcon", Icon("Icon beside the note")),
        ),
        layouts=(Layout("notice", "Notice panel"),),
    ),
    SectionType(
        "steps",
        "Steps",
        "Numbered steps, each with an optional icon, image, link and status.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("stepLabel", Text("Word before the step number", max_length=40)),
            (
                "steps",
                Items(
                    "Steps",
                    fields=(
                        ("icon", Icon()),
                        ("title", Text("Title", True, max_length=120)),
                        ("text", Text("Text", max_length=600, multiline=True)),
                        ("link", Link("Step link")),
                        status(),
                        card_image(),
                    ),
                    item_label="Step",
                ),
            ),
            awaiting_label('Label for steps that are "awaiting"'),
            more_link(),
        ),
        layouts=(
            Layout("numbered", "Numbered cards"),
            Layout("connected", "Connected strip with icons"),
            Layout("path", "Path on navy"),
            Layout("journey", "Vertical journey"),
        ),
    ),
    SectionType(
        "faq_list",
        "Questions and answers",
        "Questions grouped under optional headings.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("navLabel", Text("Name of the topic list for screen readers", max_length=80)),
            awaiting_label('Label for answers that are "awaiting"'),
            (
                "groups",
                Items(
                    "Groups",
                    fields=(
                        ("icon", Icon()),
                        ("title", Text("Group heading", max_length=120)),
                        (
                            "questions",
                            Items(
                                "Questions",
                                fields=(
                                    ("question", Text("Question", True, max_length=200)),
                                    ("answer", RichText("Answer", True, max_length=2000)),
                                    status("Answer status"),
                                ),
                                item_label="Question",
                            ),
                        ),
                    ),
                    max_items=12,
                    item_label="Group",
                ),
            ),
            more_link("Link to more questions"),
        ),
        layouts=(
            Layout("topics", "Topics beside the questions"),
            Layout("preview", "Short list beside the heading"),
        ),
    ),
    SectionType(
        "programme_overview",
        "Programmes",
        "The programmes and their classes, using the shared records.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("classLabel", Text("Word before the class number", max_length=40)),
            ("programmes", programme_bands()),
            ("classes", class_items()),
            more_link(),
        ),
        layouts=(Layout("roadmap", "Class 6 to 12 track"),),
    ),
    SectionType(
        "class_selector",
        "Class selector",
        "Links to the class pages, grouped by programme. Every class looks the same.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("classLabel", Text("Word before the class number", max_length=40)),
            ("currentLabel", Text("Label for the page you are on", max_length=60)),
            ("programmes", programme_bands()),
            ("classes", class_items()),
            more_link(),
        ),
        layouts=(
            Layout("plain", "Heading only"),
            Layout("text-link", "Heading with a text link"),
            Layout("button", "Heading with a button"),
        ),
    ),
    SectionType(
        "class_overview",
        "Class overview",
        "The introduction, subjects, boards and facts of one class page.",
        (
            eyebrow(),
            heading(),
            intro(),
            ("classesLabel", Text("Label above the class links", max_length=120)),
            ("classes", class_items()),
            ("subjectsHeading", Text("Subjects heading", max_length=120)),
            (
                "subjects",
                Items(
                    "Subjects",
                    fields=(
                        ("subject", Ref("Subject", True, target="subject")),
                        ("text", Text("Text", max_length=300)),
                        ("link", Link("Link")),
                        card_image(),
                    ),
                    max_items=12,
                    item_label="Subject",
                ),
            ),
            ("boardsHeading", Text("Boards heading", max_length=120)),
            (
                "boards",
                Items(
                    "Boards",
                    fields=(
                        ("board", Ref("Board", True, target="board")),
                        ("text", Text("Text", max_length=300)),
                        ("link", Link("Link")),
                        card_image(),
                    ),
                    max_items=8,
                    item_label="Board",
                ),
            ),
            (
                "detailsPending",
                Text(
                    "Text while subjects and boards are awaiting approval",
                    max_length=300,
                    multiline=True,
                ),
            ),
            disclaimer(),
            ("factsHeading", Text("Heading above the facts", max_length=120)),
            ("facts", fact_items()),
            awaiting_label(),
        ),
        layouts=(Layout("overview", "Navy panel and facts"),),
        kinds=("class",),
    ),
    SectionType(
        "board_cards",
        "Boards",
        "Cards for the boards, using the shared board records.",
        (
            eyebrow(),
            heading(),
            intro(),
            (
                "boards",
                Items(
                    "Boards",
                    fields=(
                        ("board", Ref("Board", True, target="board")),
                        ("icon", Icon()),
                        ("text", Text("Text", max_length=600, multiline=True)),
                        ("link", Link("Link")),
                        card_image(),
                        accent(),
                    ),
                    max_items=8,
                    item_label="Board",
                ),
            ),
            disclaimer(),
            more_link(),
        ),
        layouts=(
            Layout("cards", "Board cards"),
            Layout("comparison", "Comparison rows"),
            Layout("element-tiles", "Element tiles"),
        ),
    ),
    SectionType(
        "subject_cards",
        "Subjects",
        "Cards for the subjects, using the shared subject records.",
        (
            eyebrow(),
            heading(),
            intro(),
            awaiting_label("Label while profiles or details are awaiting approval"),
            (
                "subjects",
                Items(
                    "Subjects",
                    fields=(
                        ("subject", Ref("Subject", True, target="subject")),
                        ("levelLabel", Text("Class label", max_length=60)),
                        ("icon", Icon()),
                        ("text", Text("Text", max_length=600, multiline=True)),
                        *tags(),
                        ("link", Link("Link")),
                        card_image(),
                    ),
                    max_items=12,
                    item_label="Subject",
                ),
            ),
        ),
        layouts=(
            Layout("cards", "Subject cards"),
            Layout("companion", "One subject beside the text"),
            Layout("faculty-panels", "Faculty panels"),
        ),
    ),
    SectionType(
        "board_profile",
        "Board details",
        "The subjects and facts panel of a class-and-board page.",
        (
            heading(),
            (
                "subjects",
                Items(
                    "Subjects",
                    fields=(
                        ("subject", Ref("Subject", True, target="subject")),
                        ("levelLabel", Text("Class label", max_length=60)),
                        *tags(),
                        ("link", Link("Link")),
                        card_image(),
                    ),
                    max_items=12,
                    item_label="Subject",
                ),
            ),
            ("factsLabel", Text("Name of the facts panel for screen readers", max_length=80)),
            ("officialNameLabel", Text("Label before the board's full name", max_length=80)),
            ("facts", fact_items()),
            disclaimer(),
        ),
        layouts=(Layout("profile", "Subjects and facts panel"),),
        kinds=("board",),
    ),
    SectionType(
        "related_links",
        "Related links",
        "A list of links to other pages.",
        (
            eyebrow(),
            heading(),
            (
                "links",
                Items(
                    "Links",
                    fields=(
                        ("label", Text("Link text", True, max_length=80)),
                        ("href", Href("Link address", True)),
                        ("description", Text("Description", max_length=300)),
                        ("icon", Icon()),
                    ),
                    max_items=12,
                    item_label="Link",
                ),
            ),
        ),
        layouts=(Layout("cards", "Link cards"),),
    ),
    SectionType(
        "contact_details",
        "Contact details",
        "Approved contact details only. Unconfirmed details stay marked as awaiting.",
        (
            eyebrow(),
            heading(),
            intro(),
            awaiting_label('Label for details that are "awaiting"'),
            (
                "details",
                Items(
                    "Details",
                    fields=(
                        ("icon", Icon()),
                        ("label", Text("Label", True, max_length=60)),
                        (
                            "status",
                            Choice(
                                "Status",
                                choices=("awaiting", "confirmed"),
                                default_value="awaiting",
                            ),
                        ),
                        ("value", Text("Approved detail", max_length=200)),
                        ("href", Href("Link (phone, email or web address)")),
                        (
                            "placeholder",
                            Text("Text while awaiting approval", max_length=300, multiline=True),
                        ),
                    ),
                    max_items=12,
                    item_label="Detail",
                ),
            ),
        ),
        layouts=(Layout("channels", "Contact cards"),),
    ),
    SectionType(
        "location",
        "Location",
        "The approved address, or a notice while it is awaiting approval. No map is embedded.",
        (
            eyebrow(),
            heading(),
            intro(),
            (
                "status",
                Choice("Status", choices=("awaiting", "confirmed"), default_value="awaiting"),
            ),
            awaiting_label('Label while the address is "awaiting"'),
            ("addressHeading", Text("Address heading", max_length=80)),
            ("address", Text("Approved address", max_length=400, multiline=True)),
            ("directionsLink", Link("Directions link")),
            (
                "placeholder",
                Text("Text while awaiting approval", max_length=300, multiline=True),
            ),
            (
                "placeholderNote",
                Text("Note while awaiting approval", max_length=300, multiline=True),
            ),
            ("artworkCaption", Text("Text under the map artwork", max_length=200)),
        ),
        layouts=(Layout("artwork", "Address beside map artwork"),),
    ),
    SectionType(
        "form_section",
        "Form",
        "The enquiry or contact form. Fields, validation and security stay in "
        "code; only the wording is editable.",
        (
            ("form", FORM),
            eyebrow(),
            heading(),
            intro(),
            ("asideHeading", Text("Side panel heading", max_length=120)),
            ("asideText", Text("Side panel text", max_length=600, multiline=True)),
            (
                "points",
                Items(
                    "Side panel points",
                    fields=(
                        ("icon", Icon()),
                        ("title", Text("Title", True, max_length=120)),
                        ("text", Text("Text", max_length=600, multiline=True)),
                    ),
                    max_items=8,
                    item_label="Point",
                ),
            ),
            ("asideLink", Link("Side panel link")),
            *FORM_TEXT,
            ("privacyLink", Link("Privacy notice link used in the tick-box text")),
        ),
        layouts=(
            Layout("panel-right", "Form with a side panel"),
            Layout("panel-left", "Text beside the form"),
        ),
        unique=True,
        kinds=("form",),
        locked=True,
    ),
    SectionType(
        "legal_document",
        "Legal document",
        "A policy or a draft notice, in sections.",
        (
            ("badge", Text("Status badge", max_length=80)),
            heading(),
            intro(),
            ("updatedLabel", Text("Last-updated text", max_length=120)),
            ("versionLabel", Text("Label before the version", max_length=60)),
            (
                "version",
                Text(
                    "Notice version",
                    max_length=32,
                    help="On the Privacy Policy page this must match the version the forms use, "
                    "or the page cannot be published.",
                ),
            ),
            ("navLabel", Text("Name of the contents list for screen readers", max_length=80)),
            awaiting_label('Label for sections that are "awaiting"'),
            (
                "sections",
                Items(
                    "Sections",
                    fields=(
                        ("heading", Text("Heading", True, max_length=160)),
                        status(),
                        ("body", RichText("Text", True)),
                    ),
                    max_items=24,
                    item_label="Section",
                ),
            ),
        ),
        layouts=(Layout("document", "Document with contents list"),),
        unique=True,
        kinds=("legal", "custom"),
    ),
    SectionType(
        "student_portal",
        "Student Login",
        "Explains the learning portal. The portal address is a site setting "
        "that only a Super Admin can change.",
        (
            ("icon", Icon()),
            eyebrow(),
            heading(True),
            ("text", Text("Text", max_length=600, multiline=True)),
            ("buttonLabel", Text("Button text", True, max_length=60)),
        ),
        layouts=(Layout("band", "Navy band"),),
    ),
    SectionType(
        "testimonials",
        "Testimonials",
        "Published testimonials, chosen from the Testimonials screen. Their words, "
        "names and photos come from the testimonial records and cannot be changed here. "
        "A testimonial that is unpublished or whose consent is withdrawn disappears at once.",
        (
            eyebrow(),
            heading(),
            intro(),
            (
                "testimonials",
                Items(
                    "Testimonials",
                    True,
                    fields=(("testimonial", Ref("Testimonial", True, target="testimonial")),),
                    max_items=12,
                    item_label="Testimonial",
                ),
            ),
        ),
        layouts=(Layout("cards", "Quote cards"), Layout("quotes", "Large quotes")),
        kinds=("home", "standard", "class", "board", "subject", "custom"),
    ),
)
TYPES_BY_KEY = {section_type.key: section_type for section_type in TYPES}


def library() -> list[dict]:
    return [section_type.describe() for section_type in TYPES]
