import { useEffect, useState } from "react";
import { api, pct, pretty, type BehaviorProfile, type Character, type Meta, type ProfileKey } from "../api";

const KEYS: ProfileKey[] = ["driver", "influencer", "stabilizer", "analyzer", "unknown"];
const lines = (s: string) => s.split("\n").map(x => x.trim()).filter(Boolean);

export function ProfileSelector({ meta, value, onChange }: { meta: Meta; value: BehaviorProfile; onChange: (p: BehaviorProfile) => void }) {
  return (
    <div>
      <label className="f">Primary behavioral profile</label>
      <div className="chips">
        {KEYS.map(k => (
          <button key={k} className={`chip ${value.primary === k ? "on" : ""}`} title={meta.profiles[k].motivated_by.join(", ")}
            onClick={() => onChange({ primary: k, secondary: k === "unknown" || value.secondary === k ? "unknown" : value.secondary })}>
            {meta.profiles[k].type !== "?" ? `Type ${meta.profiles[k].type} · ` : ""}{meta.profiles[k].label}
          </button>
        ))}
      </div>
      {value.primary !== "unknown" && (
        <>
          <label className="f">Secondary profile (optional)</label>
          <div className="chips">
            {KEYS.filter(k => k !== value.primary).map(k => (
              <button key={k} className={`chip ${value.secondary === k ? "on" : ""}`} onClick={() => onChange({ ...value, secondary: k })}>{meta.profiles[k].label}</button>
            ))}
          </div>
        </>
      )}
      <p className="small muted">
        {value.primary !== "unknown" ? `${meta.profiles[value.primary].label}: ${meta.profiles[value.primary].traits.join(", ")}; motivated by ${meta.profiles[value.primary].motivated_by.join(", ")}. ` : ""}
        Profiles nudge predictions softly. They are inferences, not facts, and DISC-style typologies are not scientifically validated.
      </p>
    </div>
  );
}

const EMPTY = { name: "", kind: "fictional", habits: "", goals: "", fears: "", previous_decisions: "" };

export default function Characters({ meta }: { meta: Meta }) {
  const [list, setList] = useState<Character[]>([]);
  const [editing, setEditing] = useState<number | null>(null);
  const [f, setF] = useState({ ...EMPTY });
  const [profile, setProfile] = useState<BehaviorProfile>({ primary: "unknown", secondary: "unknown" });
  const [err, setErr] = useState("");

  const load = () => api.characters().then(setList).catch(e => setErr(e.message));
  useEffect(() => { load(); }, []);

  const edit = (c: Character) => {
    setEditing(c.id);
    setF({ name: c.name, kind: c.kind, habits: c.habits.join("\n"), goals: c.goals.join("\n"), fears: c.fears.join("\n"), previous_decisions: c.previous_decisions.join("\n") });
    setProfile(c.behavior_profile);
  };
  const save = async () => {
    setErr("");
    const existing = list.find(c => c.id === editing);
    const body: any = {
      ...(existing ?? {}), name: f.name, kind: f.kind, habits: lines(f.habits), goals: lines(f.goals), fears: lines(f.fears),
      previous_decisions: lines(f.previous_decisions), behavior_profile: { primary: profile.primary, secondary: profile.secondary },
    };
    for (const k of ["id", "created_at", "updated_at", "outcome_history", "completeness"]) delete body[k];
    try {
      if (editing) await api.updateCharacter(editing, body); else await api.createCharacter(body);
      setEditing(null); setF({ ...EMPTY }); setProfile({ primary: "unknown", secondary: "unknown" }); load();
    } catch (e: any) { setErr(e.message); }
  };
  const del = async (id: number) => { await api.deleteCharacter(id); load(); };

  return (
    <div className="grid">
      <div className="card">
        <h2>{editing ? "Edit character" : "New character"}</h2>
        <label className="f">Name</label>
        <input type="text" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} />
        <label className="f">Who is this?</label>
        <select value={f.kind} onChange={e => setF({ ...f, kind: e.target.value })}>
          <option value="self">Myself</option><option value="fictional">Fictional</option>
          <option value="historical">Historical figure</option><option value="consenting_person">A person who consents</option>
        </select>
        <ProfileSelector meta={meta} value={profile} onChange={setProfile} />
        {(["habits", "goals", "fears", "previous_decisions"] as const).map(k => (
          <div key={k}><label className="f">{pretty(k)} (one per line)</label>
            <textarea value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></div>
        ))}
        <div className="row">
          <button className="btn" disabled={!f.name.trim()} onClick={save}>{editing ? "Save" : "Create"}</button>
          {editing && <button className="btn ghost" onClick={() => { setEditing(null); setF({ ...EMPTY }); }}>Cancel</button>}
        </div>
        {err && <p className="err">{err}</p>}
        <p className="small muted">Use profiles for yourself, fictional or historical people, or people who consent. Unknown stays unknown.</p>
      </div>
      <div>
        {list.map(c => (
          <div key={c.id} className="card">
            <div className="between"><h3>{c.name}</h3><span className="muted small">{pretty(c.kind)} · {pct(c.completeness)} known</span></div>
            <div className="small">Profile: <b>{meta.profiles[c.behavior_profile.primary].label}</b>
              {c.behavior_profile.secondary !== "unknown" && <> / {meta.profiles[c.behavior_profile.secondary].label}</>}</div>
            {c.habits.length > 0 && <div className="small muted">Habits: {c.habits.join("; ")}</div>}
            <div className="row"><button className="btn ghost small" onClick={() => edit(c)}>Edit</button>
              <button className="btn ghost small" onClick={() => del(c.id)}>Delete</button></div>
          </div>
        ))}
      </div>
    </div>
  );
}
