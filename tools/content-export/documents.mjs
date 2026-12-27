/**
 * Describes the 23 current website pages as CMS page documents.
 *
 * All wording comes from frontend/src/content. The few values that live in
 * page components instead (for example the Parents icons or the class banner
 * pattern) are repeated here; export.mjs also renders every real page, and
 * the import command compares the two, so a mistake here is reported.
 */
const slug = (text) =>
  String(text)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-/, "")
    .slice(0, 36)
    .replace(/-$/, "") || "item";

/** Adds a stable id and a visible switch; keeps the given order. */
function ids(items) {
  const used = {};
  return items.map(({ order, published, ...item }) => {
    let id = item.id ?? slug(item.label ?? item.title ?? item.question ?? item.text ?? "item");
    used[id] = (used[id] ?? 0) + 1;
    if (used[id] > 1) id += `-${used[id]}`;
    return { ...item, id, visible: published ?? true };
  });
}
const sorted = (items) => ids([...items].sort((a, b) => (a.order ?? 0) - (b.order ?? 0)));
const link = (value) => value && { label: value.label, href: value.href };
const links = (items) => sorted(items).map(({ id, visible, label, href }) => ({ id, visible, label, href }));
const rich = (text) => [{ type: "paragraph", children: [{ text }] }];
const texts = (items) => ids(items.map((text) => ({ text })));
const head = ({ eyebrow, heading, intro }) => ({ eyebrow, heading, intro });
const cards = (items) =>
  sorted(items).map((x) => ({
    id: x.id,
    visible: x.visible,
    icon: x.icon,
    title: x.title,
    text: x.text,
    link: link(x.link),
  }));
const facts = (items) =>
  sorted(items).map(({ id, visible, icon, label, value, status }) => ({ id, visible, icon, label, value, status }));

/** `source` supplies the draft and published marks exactly as they are today. */
const section = (id, type, layout, content, source = {}, { anchor, joined } = {}) => ({
  id,
  type,
  visible: source.published ?? true,
  wording: source.draft === false ? "approved" : "draft",
  settings: { layout, ...(anchor && { anchor }), ...(joined && { joined }) },
  content,
});

const hero = (h, layout = "artwork", extra = {}) =>
  section(
    "hero",
    "hero",
    layout,
    {
      eyebrow: h.eyebrow,
      title: h.title,
      intro: h.intro,
      image: h.image,
      pattern: h.pattern ?? "grid",
      highlights: texts(h.highlights ?? []),
      links: links(h.links ?? []),
      ...extra,
    },
    h,
  );
const callToAction = (c, layout = "band", id = "cta") =>
  section(
    id,
    "cta_band",
    layout,
    {
      icon: c.icon,
      eyebrow: c.eyebrow,
      heading: c.heading,
      text: c.text,
      links: links(c.links),
      showPortal: Boolean(c.portalText),
      portalText: c.portalText,
    },
    c,
  );
const cardGrid = (id, layout, s, items, extra = {}, options = {}) =>
  section(id, "card_grid", layout, { ...head(s), cards: cards(items), ...extra }, s, options);
const pending = (id, s) =>
  section(
    id,
    "pending_notice",
    "notice",
    {
      label: "Awaiting approval",
      icon: "document",
      title: s.title,
      text: s.text,
      note: s.note,
      noteIcon: s.note && "shield",
    },
    s,
  );

export async function buildDocuments(load) {
  const content = (name) => load(`content/${name}.ts`);
  const { home } = await content("home");
  const academics = await content("academics");
  const classes = await content("classes");
  const class10 = await content("class10");
  const { legalPages } = await content("legal");
  const forms = await content("forms");
  const { aboutPage } = await content("pages/about");
  const { admissionsPage } = await content("pages/admissions");
  const { contactPage } = await content("pages/contact");
  const { enquiryPage } = await content("pages/enquiry");
  const { facultyPage } = await content("pages/faculty");
  const { faqPage } = await content("pages/faq");
  const { programmesPage } = await content("pages/programmes");
  const { teachingMethodPage } = await content("pages/teaching-method");
  const { subjectPages } = await content("pages/subjects");

  const programmes = academics.visible(academics.programmes);
  const boards = academics.visible(academics.boards);
  const subjects = academics.visible(academics.subjects);
  const { classSelector } = classes;

  // --- shared academic records ----------------------------------------------
  const records = {
    programmes: programmes.map((p) => ({ key: p.id, name: p.name, order: p.order })),
    classes: academics.allClassLevels.map((c) => ({
      number: c.number,
      name: `Class ${c.number}`,
      programme: c.programme,
      order: c.number,
    })),
    boards: boards.map((b) => ({ key: b.id, name: b.fullName, shortName: b.name, order: b.order })),
    subjects: subjects.map((s) => ({ key: s.id, name: s.name, order: s.order })),
  };

  // --- parts that use the shared records ------------------------------------
  const boardIcon = { cbse: "columns", "telangana-ssc": "landmark", "ap-ssc": "book" };
  const programmeBands = (withText) =>
    programmes.map((p) => ({ id: p.id, programme: p.id, rangeLabel: p.classes, text: withText ? p.note : "" }));
  const classItems = (levels, label) =>
    levels.map((c) => ({
      id: `class-${c.number}`,
      classLevel: c.number,
      link: { label: label(c.number), href: c.href },
    }));
  const selector = (id, layout, s, source, options) =>
    section(
      id,
      "class_selector",
      layout,
      {
        ...head(s),
        classLabel: classSelector.classLabel,
        currentLabel: classSelector.currentLabel,
        programmes: programmeBands(false),
        classes: classItems(academics.allClassLevels, () => classSelector.linkLabel),
        moreLink: link(s.link),
      },
      source,
      options,
    );
  const boardItems = (prefix, list, text, { accent, icons = true } = {}) =>
    list.map((b) => ({
      id: b.id,
      board: b.id,
      icon: icons ? boardIcon[b.id] : undefined,
      text,
      accent,
      link: { label: `${prefix} ${b.name}`, href: b.href },
    }));
  const subjectItems = (boardNames) =>
    subjects.map((s) => ({
      id: s.id,
      subject: s.id,
      levelLabel: s.level,
      tagsLabel: `${home.subjects.boardsLabel}: ${s.name}`,
      tags: texts(boardNames),
      link: { label: `${home.subjects.linkPrefix} ${s.name}`, href: s.href },
    }));

  const pages = [];
  const add = (path, kind, seo, breadcrumbs, sections, about = {}) =>
    pages.push({
      path,
      kind,
      title: path === "/" ? "Home" : seo.title,
      ...about,
      content: {
        seo: { title: seo.title, description: seo.description },
        breadcrumbs: ids(breadcrumbs),
        sections,
      },
    });
  /** Pages whose content file has a hero, ordered sections and a cta. */
  const addStandard = (path, kind, page, build, about) =>
    add(
      path,
      kind,
      page.meta,
      page.breadcrumbs,
      [
        hero(page.hero),
        ...Object.entries(page.sections)
          .sort((a, b) => a[1].order - b[1].order)
          .map(([key, s]) => build[key](s)),
        callToAction(page.cta),
      ],
      about,
    );

  // --- homepage -------------------------------------------------------------
  const homeSections = {
    about: (s, o) =>
      section(
        "about",
        "card_grid",
        "value-cards",
        { eyebrow: s.eyebrow, heading: s.heading, intro: s.statement, cards: cards(s.pillars) },
        o,
        { anchor: "about" },
      ),
    learning: (s, o) =>
      section("learning", "card_grid", "numbered-panel", { ...head(s), cards: cards(s.blocks) }, o),
    programmes: (s, o) => selector("programmes", "text-link", s, o, { anchor: "classes" }),
    curriculum: (s, o) =>
      section(
        "curriculum",
        "board_cards",
        "cards",
        {
          eyebrow: s.eyebrow,
          heading: s.heading,
          boards: boardItems(s.linkPrefix, boards, s.scope),
          disclaimer: s.disclaimer,
        },
        o,
        { anchor: "boards" },
      ),
    subjects: (s, o) =>
      section(
        "subjects",
        "subject_cards",
        "cards",
        { eyebrow: s.eyebrow, heading: s.heading, subjects: subjectItems(s.boards) },
        o,
        { anchor: "subjects" },
      ),
    approach: (s, o) =>
      section(
        "approach",
        "steps",
        "path",
        {
          eyebrow: s.eyebrow,
          heading: s.heading,
          intro: s.text,
          steps: ids(s.steps.map((title) => ({ title }))),
          moreLink: link(s.link),
        },
        o,
      ),
    "getting-started": (s, o) =>
      section("getting-started", "steps", "numbered", { ...head(s), steps: cards(s.steps) }, o),
    parents: (s, o) =>
      section(
        "parents",
        "fact_list",
        "panel",
        {
          eyebrow: s.eyebrow,
          heading: s.heading,
          statement: s.paragraph,
          icons: ["users", "laptop", "map-pin"].map((icon) => ({ id: icon, icon })),
          factsHeading: s.factsHeading,
          facts: facts(s.facts),
        },
        o,
      ),
    faq: (s, o) =>
      section(
        "faq",
        "faq_list",
        "preview",
        {
          eyebrow: s.eyebrow,
          heading: s.heading,
          groups: [
            {
              id: "preview",
              questions: ids(s.items).map((q) => ({ id: q.id, question: q.question, answer: rich(q.answer) })),
            },
          ],
          moreLink: link(s.link),
        },
        o,
      ),
    cta: (s, o) => callToAction({ ...s, ...o }),
  };
  add("/", "home", home.meta, [], [
    hero({ ...home.hero, intro: home.hero.subtext, links: [home.hero.primaryCta], image: undefined }, "home", {
      showPortalButton: true,
      classStripLabel: home.hero.classStrip.label,
    }),
    ...[...home.sections]
      .sort((a, b) => a.order - b.order)
      .map(({ id, published }) => {
        const s = home[id === "getting-started" ? "gettingStarted" : id];
        return homeSections[id](s, { published, draft: s.draft });
      }),
  ]);

  // --- standard pages -------------------------------------------------------
  addStandard("/about", "standard", aboutPage, {
    identity: (s) =>
      section("identity", "fact_list", "statement", { ...head(s), statement: s.statement, facts: facts(s.facts) }, s),
    values: (s) => cardGrid("values", "initials", s, s.items),
    offer: (s) => {
      const grid = cardGrid("offer", "feature-tiles", s, s.cards, { note: s.note, moreLink: link(s.noteLink) });
      grid.content.cards[0].accent = "10";
      return grid;
    },
    independence: (s) =>
      section(
        "independence",
        "text_block",
        "centred",
        { icon: "landmark", eyebrow: s.eyebrow, heading: s.heading, body: rich(s.text) },
        s,
      ),
    story: (s) => pending("story", s),
  });
  addStandard("/admissions", "standard", admissionsPage, {
    status: (s) =>
      section(
        "status",
        "fact_list",
        "status-board",
        {
          ...head(s),
          confirmedLabel: s.statusLabels.confirmed,
          awaitingLabel: s.statusLabels.awaiting,
          facts: facts(s.items),
        },
        s,
        { anchor: "admissions-status" },
      ),
    programmes: (s) => selector("programmes", "button", s, s),
    explore: (s) => section("explore", "steps", "connected", { ...head(s), steps: cards(s.steps) }, s),
    procedure: (s) => pending("procedure", s),
  });
  addStandard("/faculty", "standard", facultyPage, {
    subjects: (s) =>
      section(
        "subjects",
        "subject_cards",
        "faculty-panels",
        {
          ...head(s),
          awaitingLabel: s.pendingLabel,
          subjects: sorted(s.areas).map((a) => ({
            id: a.id,
            visible: a.visible,
            subject: subjects.find((x) => x.symbol === a.subject).id,
            levelLabel: a.level,
            icon: "user",
            text: a.text,
            link: link(a.link),
          })),
        },
        s,
      ),
    profiles: (s) => pending("profiles", s),
    values: (s) => cardGrid("values", "badges", { ...s, intro: s.text }, s.items, { moreLink: link(s.link) }),
  });
  addStandard("/faq", "standard", faqPage, {
    questions: (s) =>
      section(
        "questions",
        "faq_list",
        "topics",
        {
          ...head(s),
          navLabel: s.navLabel,
          awaitingLabel: s.awaitingLabel,
          groups: sorted(s.categories).map((g) => ({
            id: g.id,
            visible: g.visible,
            icon: g.icon,
            title: g.title,
            questions: sorted(g.items).map((q) => ({
              id: q.id,
              visible: q.visible,
              question: q.question,
              answer: rich(q.answer),
              status: q.status,
            })),
          })),
        },
        s,
        { anchor: "faq-questions" },
      ),
    more: (s) => callToAction(s, "centred-card", "more"),
  });
  addStandard("/programmes", "standard", programmesPage, {
    roadmap: (s) =>
      section(
        "roadmap",
        "programme_overview",
        "roadmap",
        {
          ...head(s),
          classLabel: s.classLabel,
          programmes: programmeBands(true),
          classes: classItems(academics.allClassLevels, (n) => `Class ${n}`),
        },
        s,
        { anchor: "prog-roadmap-heading" }, // the banner button "Choose a class" jumps here
      ),
    included: (s) => cardGrid("included", "icon-rows", s, s.items),
    details: (s) => pending("details", s),
  });
  addStandard("/teaching-method", "standard", teachingMethodPage, {
    values: (s) =>
      section("values", "steps", "journey", { ...head(s), stepLabel: s.stageLabel, steps: cards(s.items) }, s),
    delivery: (s) => cardGrid("delivery", "portal-highlight", s, s.items),
    details: (s) => pending("details", s),
  });

  // --- pages with a form (wording only; the forms themselves stay in code) --
  const common = forms.formCommon;
  const messages = () => {
    const result = {
      required: common.requiredMark,
      optional: common.optionalMark,
      errorSummary: common.errorSummaryTitle,
      submitting: common.submitting,
      invalidName: common.validation.name,
      invalidMobile: common.validation.mobile,
      invalidEmail: common.validation.email,
      invalidChoice: common.validation.select,
      invalidMessageRange: common.validation.messageRange,
      invalidMessageMax: common.validation.messageMax,
      privacyLabel: common.privacy.label,
      privacyLinkLabel: common.privacy.linkLabel,
      privacyRequired: common.privacy.required,
      spamFieldLabel: common.honeypotLabel,
    };
    const states = { loading: "loading", disabled: "closed", unavailable: "unavailable" };
    for (const [key, name] of Object.entries(states)) {
      result[`${name}Title`] = common.states[key].title;
      result[`${name}Text`] = common.states[key].text;
    }
    const names = {
      invalid: "Invalid",
      rejected: "Rejected",
      rate_limited: "RateLimited",
      forbidden: "Forbidden",
      too_large: "TooLarge",
      disabled: "Disabled",
      error: "General",
      network: "Network",
    };
    for (const key of Object.keys(common.errors)) result[`error${names[key]}`] = common.errors[key];
    return result;
  };
  const choiceItems = (options) =>
    Object.entries(options).flatMap(([field, list]) =>
      sorted(list).map((o) => ({
        id: slug(`${field}-${o.value}`),
        visible: o.visible,
        field,
        value: o.value,
        label: o.label,
      })),
    );
  // Stage 4A-4: "options" holds only the choices fixed in code (wording only);
  // one list per drop-down managed in the CMS (contact topics). Board and subject
  // come from the academic records, so they are not exported as wording.
  const formWording = (form, managed = {}) => ({
    form: form.id,
    formIntro: form.intro,
    minorNote: form.minorNote,
    groups: sorted(form.groups).map((g) => ({ id: g.id, group: g.id, legend: g.legend, description: g.description })),
    fieldText: Object.entries(form.fields).map(([field, text]) => ({ id: slug(field), field, ...text })),
    options: choiceItems(
      Object.fromEntries(Object.entries(form.options).filter(([field]) => !Object.values(managed).includes(field))),
    ),
    ...Object.fromEntries(
      Object.entries(managed).map(([name, field]) => [
        name,
        sorted(form.options[field]).map((o) => ({ id: slug(o.value), visible: o.visible, value: o.value, label: o.label })),
      ]),
    ),
    classNotice: form.classNotice,
    noGuarantee: form.noGuarantee,
    submitLabel: form.submit,
    successTitle: form.success.title,
    successText: form.success.text,
    successAgain: form.success.again,
    messages: messages(),
    privacyLink: { label: common.privacy.linkLabel, href: common.privacy.href },
  });
  addStandard("/contact", "form", contactPage, {
    details: (s) =>
      section(
        "details",
        "contact_details",
        "channels",
        {
          ...head(s),
          awaitingLabel: s.pendingLabel,
          details: sorted(s.items).map((d) => ({
            id: d.id,
            visible: d.visible,
            icon: d.icon,
            label: d.label,
            status: d.status === "published" ? "confirmed" : "awaiting",
            value: d.value,
            href: d.href,
            placeholder: d.placeholder,
          })),
        },
        s,
      ),
    location: (s) =>
      section(
        "location",
        "location",
        "artwork",
        {
          ...head(s),
          status: "awaiting",
          awaitingLabel: s.pendingLabel,
          addressHeading: s.addressHeading,
          placeholder: s.placeholder,
          placeholderNote: s.placeholderNote,
          artworkCaption: s.artworkCaption,
        },
        s,
      ),
    form: (s) =>
      section(
        "form",
        "form_section",
        "panel-left",
        {
          ...head(s),
          asideText: s.enquiryLink.text,
          asideLink: link(s.enquiryLink),
          ...formWording(forms.contactForm, { contactTopics: "category" }),
        },
        s,
        { anchor: "contact-form" },
      ),
    answers: (s) => cardGrid("answers", "link-rows", s, s.links),
    students: (s) =>
      section(
        "students",
        "student_portal",
        "band",
        { icon: "laptop", eyebrow: s.eyebrow, heading: s.heading, text: s.text, buttonLabel: s.link.label },
        s,
      ),
    privacy: (s) =>
      section(
        "privacy",
        "text_block",
        "inline-note",
        { icon: "shield", heading: s.heading, body: rich(s.text), moreLink: link(s.link) },
        s,
      ),
  });
  addStandard("/enquiry", "form", enquiryPage, {
    form: (s) =>
      section(
        "form",
        "form_section",
        "panel-right",
        {
          ...head(s),
          asideHeading: s.asideHeading,
          points: sorted(s.points),
          asideLink: link(s.privacyLink),
          ...formWording(forms.enquiryForm),
        },
        s,
        { anchor: "enquiry-form" },
      ),
  });

  // The four newer forms (Stage 4A-5). Their CMS pages are made by the command
  // prepare_form_pages, not by the import: this is only for the backend test that
  // compares the website's wording with those pages.
  const newForms = Object.fromEntries(
    [
      ["/enquiry/student", forms.studentForm],
      ["/enquiry/course", forms.courseForm],
      ["/enquiry/class", forms.classForm],
      ["/callback-request", forms.callbackForm, { callbackTimes: "preferred_time", callbackTopics: "topic" }],
    ].map(([path, form, managed]) => [path, formWording(form, managed)]),
  );

  // --- subject pages --------------------------------------------------------
  for (const [key, page] of Object.entries(subjectPages)) {
    const science = key === "science";
    addStandard(
      `/subjects/${key}`,
      "subject",
      page,
      {
        glance: (s) =>
          section(
            "glance",
            "fact_list",
            science ? "orbit" : "graph-paper",
            { ...head(s), facts: facts(s.facts), ...(science && { accent: "10", accentLabel: page.hero.title }) },
            s,
          ),
        boards: (s) =>
          section(
            "boards",
            "board_cards",
            science ? "element-tiles" : "comparison",
            {
              ...head(s),
              // The element tiles show a large "10" instead of an icon.
              boards: boardItems(s.linkPrefix, boards, "", science ? { accent: "10", icons: false } : {}),
              disclaimer: academics.boardDisclaimer,
            },
            s,
            { anchor: "boards" },
          ),
        syllabus: (s) => pending("syllabus", s),
        related: (s) => {
          const other = subjects.find((x) => x.id === s.subject);
          return section(
            "related",
            "subject_cards",
            "companion",
            {
              ...head(s),
              intro: s.text,
              subjects: [
                {
                  id: other.id,
                  subject: other.id,
                  levelLabel: other.level,
                  tags: texts(boards.map((b) => b.name)),
                  link: link(links(s.links)[0]),
                },
              ],
            },
            s,
          );
        },
      },
      { subject: key },
    );
  }

  // --- Classes 6–12: the same structure, each with its own content ----------
  const labels = classes.classPageLabels;
  const bandPattern = { foundation: "dots", excel: "rings", aspire: "waves" };
  for (const { number } of academics.allClassLevels) {
    const page = classes.classPage(number);
    const fill = (text) => classes.fillClass(text, number);
    const details = page.details;
    add(
      `/class-${number}`,
      "class",
      { title: page.title, description: page.intro },
      [{ label: "Home", href: "/" }, { label: labels.breadcrumbProgrammes, href: "/programmes" }, { label: page.title }],
      [
        hero(
          {
            eyebrow: page.eyebrow,
            title: page.title,
            intro: page.intro,
            highlights: [page.programme.name, page.programme.classes, "Online"],
            links: page.links,
            pattern: bandPattern[page.programme.id],
          },
          "class",
        ),
        section("overview", "class_overview", "overview", {
          eyebrow: `${page.programme.name} · ${page.programme.classes}`,
          heading: page.overviewHeading,
          intro: page.overviewText,
          classesLabel: fill(labels.bandClassesLabel),
          classes: classItems(page.programme.classLevels, (n) => `Class ${n}`),
          subjectsHeading: labels.subjectsLabel,
          subjects: (details?.subjects ?? []).map((s) => ({ id: s.key, subject: s.key, link: link(s) })),
          boardsHeading: labels.boardsLabel,
          boards: (details?.boards ?? []).map((b) => ({ id: b.key, board: b.key, link: link(b) })),
          detailsPending: fill(labels.detailsPending),
          disclaimer: academics.boardDisclaimer,
          factsHeading: labels.factsEyebrow,
          facts: facts(page.facts),
          awaitingLabel: labels.awaitingLabel,
        }),
        selector("all-classes", "plain", {
          eyebrow: page.programme.name,
          heading: page.bandHeading,
          intro: page.bandIntro,
        }),
        callToAction({ ...page.cta, eyebrow: labels.tagline, portalText: home.cta.portalText }),
      ],
      { classLevel: number },
    );
  }

  // --- Class 10 board pages -------------------------------------------------
  const boardLabels = class10.boardPageLabels;
  const motifPattern = { national: "rings", "state-a": "diagonal", "state-b": "waves" };
  for (const board of boards) {
    const page = class10.boardPages[board.id];
    const title = `${board.name} Class 10`;
    add(
      board.href,
      "board",
      { title, description: page.intro },
      [
        { label: boardLabels.breadcrumbHome, href: "/" },
        { label: boardLabels.breadcrumbClass10, href: "/class-10" },
        { label: board.name },
      ],
      [
        hero(
          {
            draft: page.draft,
            eyebrow: boardLabels.eyebrow,
            title,
            intro: page.intro,
            highlights: boardLabels.facts.map((f) => f.value),
            pattern: motifPattern[board.motif],
          },
          "board",
          { icon: boardIcon[board.id], artworkLabel: "Class 10", accent: "10" },
        ),
        section(
          "profile",
          "board_profile",
          "profile",
          {
            heading: boardLabels.subjectsHeading,
            subjects: subjectItems([board.name]),
            factsLabel: `${board.name} ${boardLabels.factsLabel}`,
            officialNameLabel: boardLabels.officialNameLabel,
            facts: facts(boardLabels.facts),
            disclaimer: academics.boardDisclaimer,
          },
          page,
        ),
        pending("pending", { draft: page.draft, title: page.pendingTitle, text: page.pendingText }),
        section(
          "other-boards",
          "board_cards",
          "cards",
          {
            heading: boardLabels.otherBoardsHeading,
            boards: boardItems(
              home.curriculum.linkPrefix,
              boards.filter((b) => b.id !== board.id),
              home.curriculum.scope,
            ),
            moreLink: { label: boardLabels.backToClass10, href: "/class-10" },
          },
          page,
          { joined: true },
        ),
        callToAction(home.cta),
      ],
      { classLevel: 10, board: board.id },
    );
  }

  // --- legal pages ----------------------------------------------------------
  for (const [id, page] of Object.entries(legalPages)) {
    const notice = page.draftNotice;
    const sections = [
      hero(
        { eyebrow: page.eyebrow, title: page.title, intro: page.intro, pattern: id === "terms" ? "dots" : "grid" },
        "legal",
        { icon: "document" },
      ),
      pending("pending", { title: page.pendingTitle, text: page.pendingText }),
    ];
    if (notice)
      sections.push(
        section(
          "notice",
          "legal_document",
          "document",
          {
            badge: notice.badge,
            heading: notice.heading,
            intro: notice.intro,
            versionLabel: notice.versionLabel,
            version: notice.version,
            navLabel: "On this page",
            awaitingLabel: notice.awaitingLabel,
            sections: sorted(notice.sections).map((s) => ({
              id: s.id,
              visible: s.visible,
              heading: s.heading,
              status: s.status,
              body: [
                ...(s.paragraphs ?? []).flatMap(rich),
                ...(s.items ? [{ type: "list", ordered: false, items: s.items.map((text) => [{ text }]) }] : []),
              ],
            })),
          },
          {},
          { anchor: notice.id, joined: true },
        ),
      );
    sections.push(
      section(
        "related",
        "related_links",
        "cards",
        {
          heading: page.related.heading,
          links: sorted(page.related.links).map(({ id: key, visible, label, href, text }) => ({
            id: key,
            visible,
            label,
            href,
            description: text,
          })),
        },
        {},
        { joined: true },
      ),
    );
    add(
      `/${id}`,
      "legal",
      { title: page.title, description: page.pendingText },
      [{ label: "Home", href: "/" }, { label: page.title }],
      sections,
    );
  }

  // Every text in the content files, to prove that nothing is left behind.
  const source = {
    home,
    boards: academics.boards,
    subjects: academics.subjects,
    programmes: academics.programmes,
    boardDisclaimer: academics.boardDisclaimer,
    about: aboutPage,
    admissions: admissionsPage,
    contact: contactPage,
    enquiry: enquiryPage,
    faculty: facultyPage,
    faq: faqPage,
    programmesPage,
    teachingMethod: teachingMethodPage,
    subjectPages,
    boardPages: class10.boardPages,
    boardPageLabels: boardLabels,
    legalPages,
    formCommon: common,
    enquiryForm: forms.enquiryForm,
    contactForm: forms.contactForm,
    classSelector,
    classPageLabels: labels,
  };
  return { records, pages, newForms, source };
}
