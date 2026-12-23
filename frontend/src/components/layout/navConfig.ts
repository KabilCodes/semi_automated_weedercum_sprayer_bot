import {
  ArrowUpDown,
  BatteryCharging,
  Camera,
  FileBarChart2,
  LayoutDashboard,
  ScanSearch,
  Scissors,
  Settings,
  SprayCan,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  shortLabel: string;
  icon: LucideIcon;
  group: "primary" | "control" | "system";
}

export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Dashboard", shortLabel: "Home", icon: LayoutDashboard, group: "primary" },
  { path: "/live", label: "Live Monitoring", shortLabel: "Live", icon: Camera, group: "primary" },
  { path: "/detect", label: "AI Weed Detection", shortLabel: "Detect", icon: ScanSearch, group: "primary" },
  { path: "/sprayer", label: "Sprayer Control", shortLabel: "Sprayer", icon: SprayCan, group: "control" },
  { path: "/weeder", label: "Weeder Control", shortLabel: "Weeder", icon: Scissors, group: "control" },
  { path: "/clearance", label: "Ground Clearance", shortLabel: "Clearance", icon: ArrowUpDown, group: "control" },
  { path: "/battery", label: "Battery & Solar", shortLabel: "Battery", icon: BatteryCharging, group: "system" },
  { path: "/reports", label: "Reports & History", shortLabel: "Reports", icon: FileBarChart2, group: "system" },
  { path: "/settings", label: "Robot Settings", shortLabel: "Settings", icon: Settings, group: "system" },
];

export const CONTROL_ITEMS = NAV_ITEMS.filter((i) => i.group === "control");
export const MORE_ITEMS = NAV_ITEMS.filter((i) => i.group === "system");
