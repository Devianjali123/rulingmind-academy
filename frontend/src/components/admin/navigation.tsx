import type { ReactNode } from "react";

import type { AdminUser } from "@/lib/admin/api";

/**
 * The Admin Console menu. `show` decides who sees an entry AND who may open
 * its screen (see ConsoleShell). Django checks the same permission again on
 * every request, so this is for clarity, not the security boundary.
 */
export type NavItem = {
  href: string;
  label: string;
  icon: ReactNode;
  show: (user: AdminUser) => boolean;
};
export type NavGroup = { label: string; items: NavItem[] };

const everyone = () => true;
const viewCms = (user: AdminUser) => user.permissions.viewCms;

function NavIcon({ children }: { children: ReactNode }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-5 shrink-0"
    >
      {children}
    </svg>
  );
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [
      {
        href: "/admin",
        label: "Dashboard",
        show: everyone,
        icon: (
          <NavIcon>
            <rect x="3.5" y="3.5" width="7" height="8" rx="2" />
            <rect x="13.5" y="3.5" width="7" height="5" rx="2" />
            <rect x="13.5" y="11.5" width="7" height="9" rx="2" />
            <rect x="3.5" y="14.5" width="7" height="6" rx="2" />
          </NavIcon>
        ),
      },
      {
        // Every role has at least its own activity report; the server
        // decides which reports each role may open.
        href: "/admin/reports",
        label: "Reports",
        show: everyone,
        icon: (
          <NavIcon>
            <path d="M4 20.5h16" />
            <rect x="5.5" y="12" width="3" height="6" rx="1" />
            <rect x="10.5" y="7" width="3" height="11" rx="1" />
            <rect x="15.5" y="9.5" width="3" height="8.5" rx="1" />
          </NavIcon>
        ),
      },
    ],
  },
  {
    label: "Website",
    items: [
      {
        href: "/admin/pages",
        label: "Website pages",
        show: viewCms,
        icon: (
          <NavIcon>
            <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
            <path d="M3.5 9h17M7.5 13h5M7.5 16h8" />
          </NavIcon>
        ),
      },
      {
        // A shortcut to the six form pages in the page editor; fields and checks stay in code.
        href: "/admin/forms",
        label: "Forms",
        show: viewCms,
        icon: (
          <NavIcon>
            <rect x="4.5" y="3.5" width="15" height="17" rx="2.5" />
            <path d="M8 8h8M8 12h8M8 16h4" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/classes",
        label: "Classes 6–12",
        show: viewCms,
        icon: (
          <NavIcon>
            <path d="M12 5 2.5 9.5 12 14l9.5-4.5z" />
            <path d="M6.5 11.8v4.4c1.5 1.5 3.4 2.3 5.5 2.3s4-.8 5.5-2.3v-4.4" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/academics",
        label: "Academic records",
        show: (user) => user.permissions.viewAcademics,
        icon: (
          <NavIcon>
            <path d="M12 6.5C10 5 7 4.5 3.5 4.5v13.5c3.5 0 6.5.5 8.5 2 2-1.5 5-2 8.5-2V4.5C17 4.5 14 5 12 6.5z" />
            <path d="M12 6.5V20" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/review",
        label: "Review",
        show: viewCms,
        icon: (
          <NavIcon>
            <path d="M8 4.5H6A2.5 2.5 0 0 0 3.5 7v11A2.5 2.5 0 0 0 6 20.5h12a2.5 2.5 0 0 0 2.5-2.5V7A2.5 2.5 0 0 0 18 4.5h-2" />
            <rect x="8" y="3" width="8" height="3.5" rx="1.2" />
            <path d="m8.5 13.5 2.5 2.5 4.5-5" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/media",
        label: "Media",
        show: viewCms,
        icon: (
          <NavIcon>
            <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
            <circle cx="8.5" cy="9.5" r="1.5" />
            <path d="m4.5 17.5 5-4.5 3 2.5 3.5-3.5 4 4" />
          </NavIcon>
        ),
      },
      {
        // Stage 5-4 (owner decision T1): not the Enquiry Manager.
        href: "/admin/testimonials",
        label: "Testimonials",
        show: (user) => user.permissions.viewTestimonials,
        icon: (
          <NavIcon>
            <path d="M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v8a1.5 1.5 0 0 1-1.5 1.5H11l-4.5 3.5V16.5H5A1.5 1.5 0 0 1 3.5 15V7A1.5 1.5 0 0 1 5 5.5Z" />
            <path d="M8 10h8M8 13h5" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/menus",
        label: "Menus",
        show: viewCms,
        icon: (
          <NavIcon>
            <path d="M8.5 6.5h12M8.5 12h12M8.5 17.5h12M4 6.5h.01M4 12h.01M4 17.5h.01" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/settings",
        label: "Site settings",
        show: viewCms,
        icon: (
          <NavIcon>
            <path d="M4 7h9M17 7h3M4 17h3M11 17h9" />
            <circle cx="15" cy="7" r="2" />
            <circle cx="9" cy="17" r="2" />
          </NavIcon>
        ),
      },
    ],
  },
  {
    // Stage 4B-5: Super Admin and Enquiry Manager only (owner decision E1).
    label: "Enquiries",
    items: [
      {
        href: "/admin/enquiries",
        label: "Enquiries",
        show: (user) => user.permissions.viewEnquiries,
        icon: (
          <NavIcon>
            <rect x="3.5" y="5" width="17" height="14" rx="2.5" />
            <path d="m4 6.5 8 6 8-6" />
          </NavIcon>
        ),
      },
    ],
  },
  {
    label: "Administration",
    items: [
      {
        href: "/admin/users",
        label: "Users and roles",
        show: (user) => user.permissions.manageUsers,
        icon: (
          <NavIcon>
            <circle cx="9" cy="8" r="3.5" />
            <path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5" />
            <path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c1.9.7 3.1 2.4 3.5 5.2" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/audit",
        label: "Audit log",
        show: everyone,
        icon: (
          <NavIcon>
            <path d="M7 3.5h7.5L19 8v12.5H7z" />
            <path d="M14 3.5V8h5M10 12.5h6M10 16h6M4 7v13.5" />
          </NavIcon>
        ),
      },
      {
        href: "/admin/account",
        label: "My account",
        show: everyone,
        icon: (
          <NavIcon>
            <circle cx="12" cy="8.5" r="4" />
            <path d="M4.5 20.5c1-4 4-6 7.5-6s6.5 2 7.5 6" />
          </NavIcon>
        ),
      },
    ],
  },
];

export function isActive(pathname: string, href: string) {
  return href === "/admin" ? pathname === "/admin" : pathname === href || pathname.startsWith(`${href}/`);
}

/** The menu entry a screen belongs to. */
export function currentItem(pathname: string): NavItem | undefined {
  return NAV_GROUPS.flatMap((group) => group.items).find((item) => isActive(pathname, item.href));
}
