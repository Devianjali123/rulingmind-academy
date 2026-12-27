/**
 * Class 10 board pages: /class-10/{cbse,telangana-ssc,ap-ssc}. The /class-10
 * page itself uses the shared class template (content/classes.ts).
 *
 * Review status: `draft: true` = newly proposed wording (Batch 2A) awaiting
 * owner approval. Facts come from academics.ts. Syllabus coverage,
 * timetables, fees and admission details are NOT published: they appear as
 * clearly labelled "Awaiting approval" placeholders.
 */
import type { BoardId } from "@/content/academics";

/** Board pages share one layout with board-specific accents and wording. */
export const boardPages: Record<BoardId, { draft: boolean; intro: string; pendingTitle: string; pendingText: string }> =
  {
    cbse: {
      draft: true,
      intro: "Online academic support in Class 10 Mathematics and Science for students of the CBSE board.",
      pendingTitle: "CBSE Class 10 details",
      pendingText: "Board-specific syllabus coverage, timetables and fees will be published here after approval.",
    },
    "telangana-ssc": {
      draft: true,
      intro: "Online academic support in Class 10 Mathematics and Science for students of the Telangana SSC board.",
      pendingTitle: "Telangana SSC Class 10 details",
      pendingText: "Board-specific syllabus coverage, timetables and fees will be published here after approval.",
    },
    "ap-ssc": {
      draft: true,
      intro: "Online academic support in Class 10 Mathematics and Science for students of the AP SSC board.",
      pendingTitle: "AP SSC Class 10 details",
      pendingText: "Board-specific syllabus coverage, timetables and fees will be published here after approval.",
    },
  };

export const boardPageLabels = {
  breadcrumbHome: "Home",
  breadcrumbClass10: "Class 10",
  eyebrow: "Class 10 board",
  subjectsHeading: "Subjects for this board",
  officialNameLabel: "Examining board",
  otherBoardsHeading: "Other boards",
  factsLabel: "facts",
  facts: [
    { label: "Class", value: "Class 10" },
    { label: "Subjects", value: "Mathematics and Science" },
    { label: "Format", value: "Online academic support" },
  ],
  backToClass10: "All Class 10 options",
} as const;
