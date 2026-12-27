/**
 * Shared academic facts used across the public pages.
 * Approved facts only:
 * - Online academic support and coaching; not a school.
 * - Programme bands: Foundation (Classes 6–8), Excel (Classes 9–10), Aspire (Classes 11–12).
 *   All seven classes (6–12) are equally available.
 * - Class 10 details published so far: Mathematics and Science for CBSE,
 *   Telangana SSC and AP SSC (the boards and subjects below).
 * - The Academy is independent and not affiliated with any examination board.
 */
import type { BoardMotifName } from "@/components/illustrations/BoardMotif";

export type BoardId = "cbse" | "telangana-ssc" | "ap-ssc";
export type SubjectId = "mathematics" | "science";

/** Approved board independence disclaimer. */
export const boardDisclaimer =
  "RULINGMIND Academy is an independent academic support provider and is not affiliated with or endorsed by any examination board.";

export const boards: readonly {
  id: BoardId;
  name: string;
  /** Publicly known name of the examining board (identification only, no affiliation implied). */
  fullName: string;
  state: string;
  motif: BoardMotifName;
  href: string;
  order: number;
  published: boolean;
}[] = [
  {
    id: "cbse",
    name: "CBSE",
    fullName: "Central Board of Secondary Education",
    state: "National board",
    motif: "national",
    href: "/class-10/cbse",
    order: 1,
    published: true,
  },
  {
    id: "telangana-ssc",
    name: "Telangana SSC",
    fullName: "Board of Secondary Education, Telangana",
    state: "Telangana",
    motif: "state-a",
    href: "/class-10/telangana-ssc",
    order: 2,
    published: true,
  },
  {
    id: "ap-ssc",
    name: "AP SSC",
    fullName: "Board of Secondary Education, Andhra Pradesh",
    state: "Andhra Pradesh",
    motif: "state-b",
    href: "/class-10/ap-ssc",
    order: 3,
    published: true,
  },
];

export const subjects: readonly {
  id: SubjectId;
  name: string;
  symbol: "math" | "science";
  level: string;
  href: string;
  order: number;
  published: boolean;
}[] = [
  {
    id: "mathematics",
    name: "Mathematics",
    symbol: "math",
    level: "Class 10",
    href: "/subjects/mathematics",
    order: 1,
    published: true,
  },
  {
    id: "science",
    name: "Science",
    symbol: "science",
    level: "Class 10",
    href: "/subjects/science",
    order: 2,
    published: true,
  },
];

export type ProgrammeId = "foundation" | "excel" | "aspire";

/**
 * One class within a programme band. All seven classes (6–12) are equally
 * available (owner decision, December 2026): there is no per-class status.
 */
export type ClassLevel = {
  number: number;
  /** Class page: /class-6 … /class-12 (one shared template). */
  href: string;
};

const level = (number: number): ClassLevel => ({ number, href: `/class-${number}` });

export const programmes: readonly {
  id: ProgrammeId;
  name: string;
  classes: string;
  /** Short, neutral description (DRAFT wording for review). */
  note: string;
  classLevels: readonly ClassLevel[];
  order: number;
  published: boolean;
}[] = [
  {
    id: "foundation",
    name: "Foundation",
    classes: "Classes 6–8",
    note: "Online academic support for Classes 6, 7 and 8.",
    classLevels: [level(6), level(7), level(8)],
    order: 1,
    published: true,
  },
  {
    id: "excel",
    name: "Excel",
    classes: "Classes 9–10",
    note: "Online academic support for Classes 9 and 10.",
    classLevels: [level(9), level(10)],
    order: 2,
    published: true,
  },
  {
    id: "aspire",
    name: "Aspire",
    classes: "Classes 11–12",
    note: "Online academic support for Classes 11 and 12.",
    classLevels: [level(11), level(12)],
    order: 3,
    published: true,
  },
];

/** Programme band of a class (6–12), e.g. for the enquiry form. */
export function programmeForClass(classNumber: number) {
  return programmes.find((programme) => programme.classLevels.some((c) => c.number === classNumber));
}

/** Every class 6–12 in order, with its programme. */
export const allClassLevels = programmes.flatMap((programme) =>
  programme.classLevels.map((classLevel) => ({
    ...classLevel,
    programme: programme.id,
    programmeName: programme.name,
    programmeClasses: programme.classes,
  })),
);

/** Sorted, published items only. */
export function visible<T extends { order: number; published: boolean }>(items: readonly T[]): T[] {
  return items.filter((item) => item.published).sort((a, b) => a.order - b.order);
}
