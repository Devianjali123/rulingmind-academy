/**
 * Page addresses of the public website (Phase 2D C3). Used by src/proxy.ts,
 * so it must not import anything server-only.
 *
 * CORE_PATHS: the 27 routes that have their own folder in src/app/(site).
 * Every other published page is a custom page, shown through the internal
 * /custom-pages route. A backend test (apps/cms/tests/test_public_live.py)
 * checks this list against the route folders and the backend's own list.
 */
export const CORE_PATHS: readonly string[] = [
  "/",
  "/about",
  "/admissions",
  "/callback-request",
  "/class-6",
  "/class-7",
  "/class-8",
  "/class-9",
  "/class-10",
  "/class-10/ap-ssc",
  "/class-10/cbse",
  "/class-10/telangana-ssc",
  "/class-11",
  "/class-12",
  "/contact",
  "/enquiry",
  "/enquiry/class",
  "/enquiry/course",
  "/enquiry/student",
  "/faculty",
  "/faq",
  "/privacy-policy",
  "/programmes",
  "/subjects/mathematics",
  "/subjects/science",
  "/teaching-method",
  "/terms",
];

const CORE = new Set(CORE_PATHS);

/** The only page addresses the CMS allows (the same rule as the backend's PATH_VALIDATOR). */
const PAGE_PATH = /^\/(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:\/[a-z0-9]+(?:-[a-z0-9]+)*)*)?$/;

export const isCorePath = (path: string) => CORE.has(path);

/** Could a CMS page live at this address? (Lowercase words and dashes, at most 200 characters.) */
export const isPagePath = (path: string) => path.length <= 200 && PAGE_PATH.test(path);
