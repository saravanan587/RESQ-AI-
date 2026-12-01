import type { NavSectionId } from "../../types/api";
import {
  Activity,
  AlertTriangle,
  Bot,
  Camera,
  FileText,
  Globe,
  LayoutDashboard,
  ShieldAlert,
  Sliders,
  Truck,
  UploadCloud,
} from "lucide-react";

export interface NavItem {
  id: NavSectionId;
  label: string;
  icon: typeof LayoutDashboard;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "analysis", label: "Disaster Analysis", icon: UploadCloud },
  { id: "detection", label: "Image & Video Detection", icon: Camera },
  { id: "damage", label: "Damage Assessment", icon: AlertTriangle },
  { id: "geospatial", label: "Geospatial Intelligence", icon: Globe },
  { id: "agents", label: "AI Agent Centre", icon: Bot },
  { id: "risk", label: "Risk Prioritisation", icon: ShieldAlert },
  { id: "response", label: "Emergency Response", icon: Truck },
  { id: "reports", label: "Reports", icon: FileText },
  { id: "settings", label: "Settings", icon: Sliders },
];

interface SidebarProps {
  activeSection: NavSectionId;
  onSelect: (id: NavSectionId) => void;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  activeSection,
  onSelect,
  isOpenMobile,
  onCloseMobile,
}: SidebarProps) {
  return (
    <>
      {isOpenMobile && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        aria-label="Primary Sidebar"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-navy-700 bg-navy-900 transition-transform duration-200 lg:static lg:translate-x-0 ${
          isOpenMobile ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center gap-3 border-b border-navy-700 px-5 py-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emergency-red/20 text-emergency-red ring-1 ring-emergency-red/40">
            <Activity className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <p className="text-base font-bold tracking-wider text-white">RESQ-AI</p>
            <p className="text-[11px] font-medium text-slate-400">
              Disaster Command Centre
            </p>
          </div>
        </div>

        <nav aria-label="Command Centre Sections" className="flex-1 space-y-1 overflow-y-auto p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => {
                  onSelect(item.id);
                  onCloseMobile();
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors ${
                  active
                    ? "bg-emergency-orange/15 text-emergency-yellow ring-1 ring-emergency-orange/40"
                    : "text-slate-300 hover:bg-navy-800 hover:text-white"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? "text-emergency-orange" : "text-slate-400"
                  }`}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-navy-700 p-4 text-xs text-slate-400">
          <p className="font-semibold text-slate-300">Decision-Support Mode</p>
          <p className="mt-1 leading-relaxed">
            AI recommendations require human verification. No live units are auto-dispatched.
          </p>
        </div>
      </aside>
    </>
  );
}
