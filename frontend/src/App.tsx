import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Navbar } from './components/common/Navbar';
import { SetupPage } from './pages/SetupPage';
import { SimulationPage } from './pages/SimulationPage';
import { MetricsPage } from './pages/MetricsPage';
import { ReplayPage } from './pages/ReplayPage';
import { HistoryPage } from './pages/HistoryPage';
import { ComparePage } from './pages/ComparePage';
import { ExperimentPage } from './pages/ExperimentPage';

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-[#0b0e14]">
        <Navbar />
        <Routes>
          <Route path="/" element={<SetupPage />} />
          <Route path="/simulation" element={<SimulationPage />} />
          <Route path="/metrics/:runId" element={<MetricsPage />} />
          <Route path="/replay/:runId" element={<ReplayPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/experiment" element={<ExperimentPage />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}
