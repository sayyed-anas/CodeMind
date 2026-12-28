import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Code2,
  LockKeyhole,
  LogIn,
  UserRound,
  Eye,
  EyeOff,
  GitBranch,
  FileCode2,
  Database,
  KeyRound,
  LoaderCircle,
} from "lucide-react";
import "./access.css";

let sessionKey = "";
const channel =
  "BroadcastChannel" in window ? new BroadcastChannel("cm.session") : null;
function reset() {
  sessionKey = "";
  window.dispatchEvent(new Event("cm-reset"));
}

async function auth(path, data) {
  const response = await fetch("/api/auth/" + path, {
    method: data ? "POST" : "GET",
    cache: "no-store",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CM-Session": sessionKey },
    body: data ? JSON.stringify(data) : undefined,
  });
  const result = await response.json();
  if (!response.ok) {
    if (path === "logout" && [401, 403].includes(response.status)) {
      reset();
      return;
    }
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Check your username and password.",
    );
  }
  return result;
}

export function requestHeaders() {
  return { "X-CM-Session": sessionKey };
}
export function sessionExpired(response) {
  if ([401, 403].includes(response.status)) reset();
}

function Graphic() {
  return (
    <aside className="auth-art">
      <div className="art-wrap">
        <div className="eyebrow">
          <GitBranch /> CODEBASE INTELLIGENCE
        </div>
        <h2>
          Follow the code.
          <br />
          See how it connects.
        </h2>
        <div className="art-scene" aria-hidden="true">
          <svg viewBox="0 0 480 265" preserveAspectRatio="none" fill="none">
            <path
              d="M230 85 V133 Q230 148 214 148 H98 Q82 148 82 164 V215 M230 148 H378 Q394 148 394 164 V215"
              stroke="#8facff"
              strokeWidth="1.8"
            />
            <circle
              cx="230"
              cy="148"
              r="6"
              fill="#a8c1ff"
              stroke="#3555bd"
              strokeWidth="3"
            />
          </svg>
          <div className="snippet">
            <div className="filename">
              <FileCode2 />
              checkout.ts<span>TypeScript</span>
            </div>
            <div>
              <i>08</i>
              <b>const</b> total = <em>validateCart</em>(items)
            </div>
            <div>
              <i>09</i>
              <b>return</b> <em>saveOrder</em>(items, total)
            </div>
          </div>
          <div className="art-node first">
            <CheckCircle2 />
            validateCart
          </div>
          <div className="art-node last">
            <Database />
            saveOrder
          </div>
        </div>
        <p>
          <LockKeyhole /> Your imports and chat history are private to your
          account.
        </p>
      </div>
    </aside>
  );
}

function SignIn({ invite, done }) {
  const [register, setRegister] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [show, setShow] = useState(false);
  async function submit(e) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    if (register && data.password !== data.confirm) {
      setError("Passwords don’t match.");
      return;
    }
    delete data.confirm;
    setBusy(true);
    setError("");
    try {
      const account = await auth(register ? "register" : "login", data);
      done(account);
      channel?.postMessage("changed");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  const EyeIcon = show ? EyeOff : Eye;
  return (
    <div className="auth-shell">
      <section className="auth-main">
        <div className="brand">
          <img className="mark" src="/mark.svg" alt="" />
          CodeMind
        </div>
        <div className="auth-center">
          <form key={String(register)} className="auth-form" onSubmit={submit}>
            <h1>{register ? "Create your account" : "Sign in to CodeMind"}</h1>
            <p>
              {register
                ? "Choose a username and password for your workspace."
                : "Open your repositories and continue your chats."}
            </p>
            <label htmlFor="username">Username</label>
            <div className="auth-field">
              <UserRound />
              <input
                name="username"
                id="username"
                required
                minLength={3}
                maxLength={32}
                autoComplete="username"
                autoCapitalize="none"
                placeholder="Your username"
                pattern="[A-Za-z0-9][A-Za-z0-9_.\-]{2,31}"
                title="Start with a letter or number. Use letters, numbers, periods, dashes or underscores."
              />
            </div>
            {register && (
              <small>
                3–32 characters. Letters, numbers, dots, dashes and underscores.
              </small>
            )}
            <label htmlFor="password">Password</label>
            <div className="auth-field">
              <LockKeyhole />
              <input
                name="password"
                id="password"
                required
                type={show ? "text" : "password"}
                minLength={12}
                maxLength={256}
                autoComplete={register ? "new-password" : "current-password"}
                placeholder={
                  register ? "At least 12 characters" : "Your password"
                }
              />
              <button
                type="button"
                aria-label={show ? "Hide password" : "Show password"}
                onClick={() => setShow((v) => !v)}
              >
                <EyeIcon />
              </button>
            </div>
            {register && (
              <>
                <label htmlFor="confirm">Confirm password</label>
                <div className="auth-field">
                  <LockKeyhole />
                  <input
                    name="confirm"
                    id="confirm"
                    type={show ? "text" : "password"}
                    required
                    minLength={12}
                    maxLength={256}
                    autoComplete="new-password"
                    placeholder="Repeat your password"
                  />
                </div>
              </>
            )}
            {register && invite && (
              <>
                <label htmlFor="invite">Invitation code</label>
                <div className="auth-field">
                  <KeyRound />
                  <input
                    name="invite"
                    id="invite"
                    type="password"
                    autoComplete="off"
                    required
                    placeholder="Code from your administrator"
                  />
                </div>
              </>
            )}
            {error && (
              <div role="alert" className="error">
                {error}
              </div>
            )}
            <button className="primary" disabled={busy}>
              {busy ? (
                <LoaderCircle className="animate-spin" />
              ) : (
                <>
                  {register ? "Create account" : "Sign in"}
                  <ArrowRight />
                </>
              )}
            </button>
            <div className="auth-switch">
              {register ? "Already have an account?" : "New to CodeMind?"}{" "}
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setRegister((v) => !v);
                  setError("");
                  setShow(false);
                }}
              >
                {register ? "Sign in" : "Create account"}
              </button>
            </div>
          </form>
        </div>
      </section>
      <Graphic />
    </div>
  );
}

export default function Access({ children }) {
  const [account, setAccount] = useState(undefined),
    [invite, setInvite] = useState(false),
    [error, setError] = useState("");
  function apply(user) {
    sessionKey = user?.csrf || "";
    setAccount(user);
  }
  useEffect(() => {
    let seq = 0;
    const check = async () => {
      const id = ++seq;
      try {
        const data = await auth("session");
        if (seq !== id) return;
        setInvite(data.invite);
        if (sessionKey && data.user?.csrf !== sessionKey) {
          apply(null);
          return;
        }
        apply(data.user);
      } catch {
        if (seq === id) {
          apply(null);
          setError("Cannot reach CodeMind. Check the server and reload.");
        }
      }
    };
    function clear() {
      seq++;
      apply(null);
    }
    function resume(e) {
      if (e.persisted) location.reload();
    }
    check();
    window.addEventListener("cm-reset", clear);
    window.addEventListener("pageshow", resume);
    channel?.addEventListener("message", clear);
    return () => {
      seq++;
      channel?.removeEventListener("message", clear);
      window.removeEventListener("cm-reset", clear);
      window.removeEventListener("pageshow", resume);
    };
  }, []);
  useEffect(() => {
    if (!account) return;
    const timer = setTimeout(
      reset,
      Math.max(0, account.expires * 1000 - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [account]);
  async function logout() {
    try {
      await auth("logout", {});
      channel?.postMessage("changed");
      reset();
    } catch {
      window.alert(
        "Could not confirm sign out. Check the connection and try again.",
      );
    }
  }
  if (error)
    return (
      <div className="loading">
        {error}
        <button className="primary" onClick={() => location.reload()}>
          Retry
        </button>
      </div>
    );
  if (account === undefined)
    return (
      <div className="loading">
        <LoaderCircle className="animate-spin" />
        Opening CodeMind…
      </div>
    );
  if (!account) return <SignIn invite={invite} done={apply} />;
  return children(account, logout);
}
