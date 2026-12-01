import { useCallback, useEffect, useState } from "react";
import type {
  AnalysisSessionSummary,
  EmergencyResourceItem,
  NavSectionId,
  RiskWeights,
  SystemInfo,
} from "./types/api";
import { apiClient } from "./services/apiClient";
import { NAV_ITEMS, Sidebar } from "./components/Layout/Sidebar";
import { Header } from "./components/Layout/Header";
import { ErrorBanner } from "./components/common/ErrorBanner";
import { OverviewView } from "./components/Overview/OverviewView";
import { DisasterAnalysisView } from "./components/Analysis/DisasterAnalysisView";
import { DetectionView } from "./components/Detection/DetectionView";
import { DamageAssessmentView } from "./components/Damage/DamageAssessmentView";
import { GeospatialView } from "./components/Geospatial/GeospatialView";
import { AgentCentreView } from "./components/Agents/AgentCentreView";
import { RiskPrioritisationView } from "./components/Risk/RiskPrioritisationView";
import { EmergencyResponseView } from "./components/Response/EmergencyResponseView";
import { ReportsView } from "./components/Reports/ReportsView";
import { SettingsView } from "./components/Settings/SettingsView";

const DEFAULT_WEIGHTS: RiskWeights = {
  people: 0.3,
  damage: 0.25,
  flood: 0.2,
  road_access: 0.15,
  facility_proximity: 0.1,
};

export function App() {
  const [activeSection, setActiveSection] = useState<NavSectionId>("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sessions, setSessions] = useState<AnalysisSessionSummary[]>([]);
  const [activeSession, setActiveSession] = useState<AnalysisSessionSummary | null>(null);
  const [geojson, setGeojson] = useState<GeoJSON.FeatureCollection | null>(null);
  const [resources, setResources] = useState<EmergencyResourceItem[]>([]);
  const [weights, setWeights] = useState<RiskWeights>(DEFAULT_WEIGHTS);
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const loadSessionContext = useCallback(async (sessionId?: string) => {
    try {
      const target = sessionId
        ? await apiClient.getSessionDetail(sessionId)
        : await apiClient.getLatestSession();
      setActiveSession(target);
      if (target) {
        const gj = await apiClient.getMapGeoJson(target.session_id);
        setGeojson(gj);
      } else {
        setGeojson(null);
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load analysis session."
      );
    }
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      setIsBusy(true);
      const [sys, sessList, resList, rw] = await Promise.all([
        apiClient.getSystemInfo(),
        apiClient.listSessions(),
        apiClient.getResources(),
        apiClient.getRiskWeights(),
      ]);
      setSystemInfo(sys);
      setSessions(sessList);
      setResources(resList);
      setWeights(rw);
      await loadSessionContext(sessList[0]?.session_id);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to connect to RESQ-AI backend."
      );
    } finally {
      setIsBusy(false);
    }
  }, [loadSessionContext]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  async function handleRunDemo(scenario: "flood_pair" | "street_rescue") {
    try {
      setErrorMessage("");
      setIsBusy(true);
      const detail = await apiClient.runDemoAnalysis(scenario);
      setActiveSession(detail);
      const [sessList, gj] = await Promise.all([
        apiClient.listSessions(),
        apiClient.getMapGeoJson(detail.session_id),
      ]);
      setSessions(sessList);
      setGeojson(gj);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to run demonstration scenario."
      );
    } finally {
      setIsBusy(false);
    }
  }

  async function handleAnalysisComplete(detail: AnalysisSessionSummary) {
    setActiveSession(detail);
    setActiveSection("detection");
    try {
      const [sessList, gj] = await Promise.all([
        apiClient.listSessions(),
        apiClient.getMapGeoJson(detail.session_id),
      ]);
      setSessions(sessList);
      setGeojson(gj);
    } catch {
      // Keep active session displayed even if secondary list refresh fails
    }
  }

  async function handleWeightsSaved(newWeights: RiskWeights) {
    setWeights(newWeights);
    if (activeSession) {
      await loadSessionContext(activeSession.session_id);
    }
  }

  const sectionTitle =
    NAV_ITEMS.find((n) => n.id === activeSection)?.label ?? "RESQ-AI";

  return (
    <div className="flex min-h-screen bg-navy-950 text-slate-100">
      <Sidebar
        activeSection={activeSection}
        onSelect={setActiveSection}
        isOpenMobile={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          title={sectionTitle}
          activeSession={activeSession}
          sessions={sessions}
          systemInfo={systemInfo}
          isBusy={isBusy}
          onSelectSession={(sid) => void loadSessionContext(sid)}
          onRunDemo={(sc) => void handleRunDemo(sc)}
          onRefresh={() => void refreshAll()}
          onToggleMobileMenu={() => setMobileMenuOpen((v) => !v)}
        />

        <main className="flex-1 space-y-5 p-4 sm:p-6">
          {errorMessage && (
            <ErrorBanner
              message={errorMessage}
              onDismiss={() => setErrorMessage("")}
            />
          )}

          {activeSection === "overview" && (
            <OverviewView
              activeSession={activeSession}
              sessions={sessions}
              onNavigate={setActiveSection}
              onRunDemo={(sc) => void handleRunDemo(sc)}
              isBusy={isBusy}
            />
          )}

          {activeSection === "analysis" && (
            <DisasterAnalysisView
              onAnalysisComplete={(s) => void handleAnalysisComplete(s)}
              onError={setErrorMessage}
            />
          )}

          {activeSection === "detection" && (
            <DetectionView session={activeSession} />
          )}

          {activeSection === "damage" && (
            <DamageAssessmentView session={activeSession} />
          )}

          {activeSection === "geospatial" && (
            <GeospatialView session={activeSession} geojson={geojson} />
          )}

          {activeSection === "agents" && (
            <AgentCentreView session={activeSession} />
          )}

          {activeSection === "risk" && (
            <RiskPrioritisationView session={activeSession} />
          )}

          {activeSection === "response" && (
            <EmergencyResponseView
              session={activeSession}
              resources={resources}
              onResourcesUpdated={setResources}
              onError={setErrorMessage}
            />
          )}

          {activeSection === "reports" && (
            <ReportsView session={activeSession} />
          )}

          {activeSection === "settings" && (
            <SettingsView
              weights={weights}
              systemInfo={systemInfo}
              onWeightsSaved={(w) => void handleWeightsSaved(w)}
              onError={setErrorMessage}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
