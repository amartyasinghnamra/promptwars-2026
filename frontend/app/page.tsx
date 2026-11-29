"use client";

import { FormEvent, useEffect, useState } from "react";

type TransparencyItem = {
  company: string;
  role: string;
  count: number;
  min_ctc: number;
  max_ctc: number;
};

type Offer = {
  id: string;
  offer_code: string;
  company: string;
  role: string;
  ctc: number;
  fixed_pay: number;
  variable_pay: number;
  verification_status: string;
  candidate_status: string;
  deterministic_flags: Array<{ code: string; message: string }>;
  ai_status: string;
};

 type Org = {
  id: string;
  name: string;
  domain: string;
  verification_status: string;
  review_note: string;
};

const DEMO_TRANSPARENCY: TransparencyItem[] = [
  { company: "Northstar Labs", role: "Software Engineer", count: 8, min_ctc: 12, max_ctc: 18 },
  { company: "Northstar Labs", role: "Product Analyst", count: 6, min_ctc: 9, max_ctc: 14 },
  { company: "BluePeak Systems", role: "Backend Engineer", count: 7, min_ctc: 15, max_ctc: 22 },
  { company: "BluePeak Systems", role: "QA Engineer", count: 5, min_ctc: 7, max_ctc: 11 },
  { company: "Greenline Mobility", role: "Data Analyst", count: 9, min_ctc: 8, max_ctc: 13 },
  { company: "Greenline Mobility", role: "Mechanical Engineer", count: 6, min_ctc: 6, max_ctc: 10 },
  { company: "Aster Health", role: "Clinical Analyst", count: 5, min_ctc: 10, max_ctc: 16 },
  { company: "Aster Health", role: "Frontend Engineer", count: 7, min_ctc: 11, max_ctc: 17 },
  { company: "Redwood Cloud", role: "DevOps Engineer", count: 8, min_ctc: 16, max_ctc: 24 },
  { company: "Redwood Cloud", role: "Security Analyst", count: 6, min_ctc: 14, max_ctc: 21 },
  { company: "Orbit Commerce", role: "Business Analyst", count: 5, min_ctc: 8, max_ctc: 12 },
  { company: "Orbit Commerce", role: "Full Stack Engineer", count: 10, min_ctc: 13, max_ctc: 20 },
];

type User = {
  id: string;
  email: string;
  full_name: string;
  role: "candidate" | "hr" | "admin";
};

function GoogleHrButton() {
  return (
    <button
      type="button"
      onClick={(event) => {
        const form = event.currentTarget.form;
        if (!form) return;
        const data = new FormData(form);
        const orgName = String(data.get("org_name") || "");
        const orgDomain = String(data.get("org_domain") || "");
        if (!orgName || !orgDomain.includes(".")) {
          window.alert("Enter organization name and domain before Google sign-in.");
          return;
        }
        const params = new URLSearchParams({ role: "hr", org_name: orgName, org_domain: orgDomain });
        window.location.href = `/api/auth/google/start?${params.toString()}`;
      }}
    >Continue with Google</button>
  );
}

export default function Home() {
  const [active, setActive] = useState<"public" | "candidate" | "hr" | "admin">("public");
  const [items, setItems] = useState<TransparencyItem[]>([]);
  const [publicStatus, setPublicStatus] = useState("Loading aggregated data...");
  const [user, setUser] = useState<User | null>(null);
  const [csrf, setCsrf] = useState("");
  const [message, setMessage] = useState("");
  const [candidateOffers, setCandidateOffers] = useState<Offer[]>([]);
  const [consentMode, setConsentMode] = useState("none");
  const [organizations, setOrganizations] = useState<Org[]>([]);
  const [companyFilter, setCompanyFilter] = useState("All companies");
  const [roleFilter, setRoleFilter] = useState("All roles");
  const [realDataAvailable, setRealDataAvailable] = useState(false);

  async function api(path: string, init?: RequestInit) {
    const response = await fetch(path, {
      ...init,
      credentials: "same-origin",
      headers: {
        ...(init?.headers || {}),
        ...(csrf ? { "X-CSRF-Token": csrf } : {}),
      },
    });
    const data = await response.json().catch(() => ({ detail: "Request failed." }));
    if (!response.ok) throw new Error(data.detail || "Request failed.");
    return data;
  }

  useEffect(() => {
    fetch("/api/transparency", { credentials: "same-origin" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Transparency data unavailable.");
        return response.json();
      })
      .then((data) => {
        const realItems = data.items || [];
        setItems(realItems);
        setRealDataAvailable(realItems.length > 0);
        setPublicStatus(realItems.length ? "Verified aggregate offers only" : "No public aggregates meet the 5-offer privacy threshold.");
      })
      .catch((error: Error) => {
        setItems([]);
        setRealDataAvailable(false);
        setPublicStatus(error.message);
      });
  }, []);

  async function registerOrLogin(event: FormEvent<HTMLFormElement>, mode: "register" | "login") {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload: Record<string, string> = Object.fromEntries(
      Array.from(form.entries()).map(([key, value]) => [key, String(value)]),
    );
    try {
      const data = await api(`/api/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      setUser(data.user);
      setCsrf(data.csrf_token || "");
      setMessage(mode === "register" ? "Account created." : "Signed in.");
      if (data.user.role) setActive(data.user.role);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Authentication failed.");
    }
  }

  useEffect(() => {
    if (user?.role === "candidate" && csrf) {
      api("/api/candidate/offers")
        .then((data) => setCandidateOffers(data.items || []))
        .catch((error: Error) => setMessage(error.message));
    }
  }, [user, csrf]);

  useEffect(() => {
    if (user?.role === "admin" && csrf) {
      api("/api/admin/organizations")
        .then((data) => setOrganizations(data.items || []))
        .catch((error: Error) => setMessage(error.message));
    }
  }, [user, csrf]);

  async function logout() {
    try {
      await api("/api/auth/logout", { method: "POST" });
      setUser(null);
      setCsrf("");
      setActive("public");
      setMessage("Signed out.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Logout failed.");
    }
  }

  async function uploadOffer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    try {
      const data = await api("/api/candidate/offers/upload", { method: "POST", body: formData });
      setMessage(`Upload received: ${data.offer_code}. Status: ${data.verification_status}.`);
      const refreshed = await api("/api/candidate/offers");
      setCandidateOffers(refreshed.items || []);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Upload failed.");
    }
  }

  async function updateCandidateStatus(offerId: string, status: string) {
    try {
      await api(`/api/candidate/offers/${offerId}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ candidate_status: status }),
      });
      const refreshed = await api("/api/candidate/offers");
      setCandidateOffers(refreshed.items || []);
      setMessage(`Offer status updated to ${status}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Status update failed.");
    }
  }

  async function updateConsent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await api("/api/candidate/consent", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: consentMode, allowed_org_ids: [] }),
      });
      setMessage("Consent settings updated.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Consent update failed.");
    }
  }

  async function issueHrOffer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = {
      candidate_email: String(form.get("candidate_email") || ""),
      role_title: String(form.get("role_title") || ""),
      ctc: Number(form.get("ctc")),
      fixed_pay: Number(form.get("fixed_pay")),
      variable_pay: Number(form.get("variable_pay")),
    };
    try {
      const data = await api("/api/hr/offers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      setMessage(`Official offer issued: ${data.offer_code}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Offer issuance failed.");
    }
  }

  async function reviewOrganization(orgId: string, status: "verified" | "rejected") {
    try {
      await api(`/api/admin/organizations/${orgId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ verification_status: status, review_note: status === "verified" ? "Synthetic organization review approved." : "Synthetic organization review rejected." }),
      });
      const refreshed = await api("/api/admin/organizations");
      setOrganizations(refreshed.items || []);
      setMessage(`Organization marked ${status}.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Organization review failed.");
    }
  }

  const activeTransparency = items.length ? items : DEMO_TRANSPARENCY;
  const filteredTransparency = activeTransparency.filter((item) =>
    (companyFilter === "All companies" || item.company === companyFilter)
    && (roleFilter === "All roles" || item.role === roleFilter)
  );
  const companyOptions = Array.from(new Set(activeTransparency.map((item) => item.company))).sort();
  const roleOptions = Array.from(new Set(activeTransparency.map((item) => item.role))).sort();

  return (
    <main>
      <header className="topbar">
        <button className="brand" onClick={() => setActive("public")}>OfferTrust</button>
        <nav aria-label="Primary">
          {["public", "candidate", "hr", "admin"].map((view) => (
            <button key={view} className={active === view ? "nav-active" : ""} onClick={() => setActive(view as typeof active)}>
              {view === "public" ? "Transparency" : view.toUpperCase()}
            </button>
          ))}
        </nav>
        {user ? <button className="button-secondary" onClick={logout}>Sign out</button> : null}
      </header>

      {message ? <div className="notice" role="status">{message}</div> : null}

      {active === "public" && (
        <section className="public-view">
          <div className="intro">
            <p className="eyebrow">Recruitment integrity, public view</p>
            <h1>Compensation trends without candidate identities.</h1>
            <p>{realDataAvailable ? "Real API aggregates take priority. Small cohorts are withheld." : "Illustrative demo data — not verified offers."}</p>
          </div>
          <div className="trust-strip">
            <span>Deterministic verification</span>
            <span>5-offer minimum cohort</span>
            <span>AI insights disabled by default</span>
          </div>
          {!realDataAvailable && <p className="demo-banner" role="note">Illustrative demo data — not verified offers.</p>}
          <div className="explorer-filters">
            <label>Company
              <select value={companyFilter} onChange={(event) => setCompanyFilter(event.target.value)}>
                <option>All companies</option>
                {companyOptions.map((company) => <option key={company}>{company}</option>)}
              </select>
            </label>
            <label>Role
              <select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)}>
                <option>All roles</option>
                {roleOptions.map((role) => <option key={role}>{role}</option>)}
              </select>
            </label>
          </div>
          <div className="table-shell">
            <div className="table-head"><span>Company</span><span>Role</span><span>{realDataAvailable ? "Verified offers" : "Illustrative offers"}</span><span>CTC range (Lakhs)</span></div>
            {filteredTransparency.map((item) => (
              <div className="table-row" key={`${item.company}-${item.role}`}>
                <strong>{item.company}</strong><span>{item.role}</span><span>{item.count}</span><span>{item.min_ctc.toLocaleString()} - {item.max_ctc.toLocaleString()}</span>
              </div>
            ))}
            {!filteredTransparency.length && <p className="empty">No records match these filters.</p>}
          </div>
        </section>
      )}

      {active !== "public" && !user && (
        <section className="auth-view">
          <div className="auth-panel">
            <p className="eyebrow">{active === "admin" ? "Administrative access" : `${active.toUpperCase()} portal`}</p>
            {active === "admin" ? (
              <>
                <h1>Admin sign in</h1>
                <p>Admin accounts must be provisioned out-of-band. Public registration does not create administrator accounts.</p>
                <form onSubmit={(event) => registerOrLogin(event, "login")}>
                  <label>Email<input name="email" type="email" required autoComplete="email" /></label>
                  <label>Password<input name="password" type="password" required minLength={8} autoComplete="current-password" /></label>
                  <button type="submit">Sign in as admin</button>
                </form>
              </>
            ) : (
              <>
                <h1>Sign in to OfferTrust</h1>
                <a className="google-button" href={`/api/auth/google/start?role=${active}`}>Continue with Google</a>
                <form onSubmit={(event) => registerOrLogin(event, "login")}>
                  <label>Email<input name="email" type="email" required autoComplete="email" /></label>
                  <label>Password<input name="password" type="password" required minLength={8} autoComplete="current-password" /></label>
                  <button type="submit">Sign in</button>
                </form>
                <h2>Create account</h2>
                <form onSubmit={(event) => registerOrLogin(event, "register")}>
                  <label>Full name<input name="full_name" required /></label>
                  <label>Email<input name="email" type="email" required /></label>
                  <label>Password<input name="password" type="password" required minLength={8} /></label>
                  {active === "hr" && <><label>Organization<input name="org_name" required /></label><label>Organization domain<input name="org_domain" required placeholder="example.com" /></label></>}
                  <input type="hidden" name="role" value={active} />
                  <button type="submit">Create {active} account</button>
                  {active === "hr" && <GoogleHrButton />}
                </form>
              </>
            )}
          </div>
        </section>
      )}

      {active === "candidate" && user?.role === "candidate" && (
        <section className="workspace">
          <h1>Candidate workspace</h1>
          <form className="upload-form" onSubmit={uploadOffer}>
            <label>Company<input name="company_name" required /></label>
            <label>Role<input name="role_title" required /></label>
            <label>CTC<input name="ctc" type="number" min="1" step="0.01" required /></label>
            <label>Fixed pay<input name="fixed_pay" type="number" min="0" step="0.01" required /></label>
            <label>Variable pay<input name="variable_pay" type="number" min="0" step="0.01" required /></label>
            <label>Offer document<input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg,.txt" required /></label>
            <button type="submit">Upload for verification</button>
          </form>
          <p className="privacy-note">Private document upload: the server validates format and stores content privately. Gemini external analysis is not enabled by default.</p>
          <h2>Your offers</h2>
          <div className="table-shell">
            {candidateOffers.map((offer) => (
              <div className="table-row" key={offer.id}>
                <strong>{offer.offer_code}</strong>
                <span>{offer.company} / {offer.role}</span>
                <span>CTC {offer.ctc.toLocaleString()}; Fixed {offer.fixed_pay.toLocaleString()}</span>
                <span>{offer.verification_status}</span>
                <button type="button" onClick={() => updateCandidateStatus(offer.id, "Accepted")}>Accept</button>
              </div>
            ))}
            {!candidateOffers.length && <p className="empty">No offers uploaded yet.</p>}
          </div>
          <h2>HR visibility consent</h2>
          <form onSubmit={updateConsent}>
            <label>Consent mode
              <select value={consentMode} onChange={(event) => setConsentMode(event.target.value)}>
                <option value="none">None</option>
                <option value="existence_only">Share offer existence only</option>
                <option value="full_comp_verified_hr">Share verified compensation with verified HR</option>
              </select>
            </label>
            <button type="submit">Save consent</button>
          </form>
        </section>
      )}

      {active === "hr" && user?.role === "hr" && (
        <section className="workspace">
          <h1>HR workspace</h1>
          <p>Organization verification is required before official offer issuance and candidate-check operations.</p>
          <form className="upload-form" onSubmit={issueHrOffer}>
            <label>Candidate email<input name="candidate_email" type="email" required /></label>
            <label>Role<input name="role_title" required /></label>
            <label>CTC<input name="ctc" type="number" min="1" step="0.01" required /></label>
            <label>Fixed pay<input name="fixed_pay" type="number" min="0" step="0.01" required /></label>
            <label>Variable pay<input name="variable_pay" type="number" min="0" step="0.01" required /></label>
            <button type="submit">Issue official offer</button>
          </form>
        </section>
      )}

      {active === "admin" && user?.role === "admin" && (
        <section className="workspace">
          <h1>Admin workspace</h1>
          <div className="table-shell">
            {organizations.map((org) => (
              <div className="table-row" key={org.id}>
                <strong>{org.name}</strong>
                <span>{org.domain}</span>
                <span>{org.verification_status}</span>
                <span>
                  <button type="button" onClick={() => reviewOrganization(org.id, "verified")}>Approve</button>{" "}
                  <button type="button" onClick={() => reviewOrganization(org.id, "rejected")}>Reject</button>
                </span>
              </div>
            ))}
            {!organizations.length && <p className="empty">No organizations pending review.</p>}
          </div>
        </section>
      )}
    </main>
  );
}
