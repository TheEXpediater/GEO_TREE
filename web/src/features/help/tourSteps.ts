import type { Role } from "@/api/types";

export interface TourStep {
  title: string;
  route: string;
  target: string;
  body: string;
  treeFromList?: boolean;
}

const shared: TourStep[] = [
  { title: "Dashboard", route: "/", target: "dashboard-overview", body: "Review current tree, GPS, assessment, and recent-activity summaries." },
  { title: "Tree Records", route: "/trees", target: "tree-records", body: "Search Tree Codes and open a real tree record to review its registration and field history." },
  { title: "Field Map", route: "/trees/map", target: "tree-map", body: "Review trees with valid GPS locations. Records without usable coordinates are reported separately." },
  { title: "Images and assessments", route: "/images", target: "images", body: "Browse registration photos and read-only leaf-assessment evidence. Open a real tree to reach its history." },
  { title: "Condition marker colors", route: "/tags", target: "tags", body: "Tags configures the colors used for condition markers on maps; it does not retrain the model." },
  { title: "Field Notes and Maintenance", route: "/trees", target: "field-notes", treeFromList: true, body: "This panel belongs to the selected tree. Review its field notes and checklist; Admin roles can add notes and manage maintenance where controls are shown." },
  { title: "Notifications & Reminders", route: "/reminders", target: "reminders", body: "These reminders come from shared tree records, assessments, and checklist items; they are not a personal assigned inbox. Review scheduled dates and available actions." },
];

const settings: TourStep[] = [
  { title: "App Release", route: "/settings?tab=release", target: "settings", body: "Review and download published application releases. This page does not build APKs." },
  { title: "AI Models", route: "/settings?tab=model", target: "settings", body: "Review read-only AI model version information. Model training is not available here." },
];

const help: TourStep = { title: "Help Center", route: "/help", target: "help-center", body: "Search page guides or replay this tour whenever you need a refresher. The upper-right question mark opens help for the current page." };

export const ADMIN_TOUR_STEPS: TourStep[] = [
  ...shared,
  { title: "Activity Log", route: "/activity", target: "activity", body: "Review significant actions with their actor and time." },
  ...settings,
  help,
];

export const SUPER_ADMIN_TOUR_STEPS: TourStep[] = [
  ...shared,
  { title: "User Management", route: "/users", target: "users", body: "Super Admin can create and manage Admin and field-user accounts, subject to the role controls shown here." },
  { title: "Activity Log", route: "/activity", target: "activity", body: "Review significant actions with their actor and time." },
  { title: "Backup & Restore", route: "/settings?tab=backup", target: "settings", body: "Super Admin can create, review, restore, and manage VANE backups. Unsynced device-only records are not in a central backup." },
  ...settings,
  help,
];

export function getTourSteps(role: Role | null | undefined): TourStep[] {
  return role === "SUPER_ADMIN" ? SUPER_ADMIN_TOUR_STEPS : ADMIN_TOUR_STEPS;
}
