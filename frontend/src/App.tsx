import { useEffect, useState } from "react";
import { api, type Meta } from "./api";
import ConsentGate from "./components/ConsentGate";
import Predict from "./screens/Predict";
import Characters from "./screens/Characters";
import SealedScreen from "./screens/Sealed";
import FutureTree from "./screens/FutureTree";
import Accuracy from "./screens/Accuracy";
import PredictYourself from "./screens/PredictYourself";

const TABS = [
  ["predict", "Predict"], ["characters", "Characters"], ["sealed", "Sealed"],
  ["tree", "Future Tree"], ["accuracy", "Accuracy"], ["self", "Predict Yourself"],
] as const;
type Tab = (typeof TABS)[number][0];

export default function App() {
  const [tab, setTab] = useState<Tab>("predict");
  const [meta, setMeta] = useState<Meta | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.meta().then(setMeta).catch(e => setErr(String(e.message || e))); }, []);

  return (
    <ConsentGate>
      <div className="app">
        <header className="top">
          <h1 className="logo">What's Next</h1>
          <span className="tag">Understand the pattern · Explore the possibilities · Anticipate the future</span>
          {meta && <span className="tag">engine {meta.engine_version} · weights {meta.weights_version}</span>}
        </header>
        <nav className="tabs">
          {TABS.map(([k, label]) => (
            <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{label}</button>
          ))}
        </nav>
        <main>
          {err && <p className="err">Could not reach the API: {err}</p>}
          {meta && tab === "predict" && <Predict meta={meta} />}
          {meta && tab === "characters" && <Characters meta={meta} />}
          {meta && tab === "sealed" && <SealedScreen meta={meta} />}
          {meta && tab === "tree" && <FutureTree meta={meta} />}
          {tab === "accuracy" && <Accuracy />}
          {tab === "self" && <PredictYourself />}
        </main>
        <p className="disclaimer">
          Predictions are possibilities, not guaranteed outcomes. <b>Experimental</b> = hand-set rules or a small seed sample;
          <b> measured</b> = observed in this app's own resolved outcomes. Predictions about people are inferences, not facts.
        </p>
      </div>
    </ConsentGate>
  );
}
