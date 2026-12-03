import type { FirebaseApp } from "firebase/app";
import type { Auth } from "firebase/auth";

export interface AuthUser {
  uid: string;
  name: string;
  email: string | null;
  photoURL: string | null;
}

const config = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
};

export const firebaseEnabled = Boolean(
  config.apiKey && config.authDomain && config.projectId && config.appId,
);

let appPromise: Promise<FirebaseApp> | null = null;

export async function getFirebaseApp(): Promise<FirebaseApp> {
  if (!appPromise) {
    appPromise = import("firebase/app").then(({ initializeApp, getApps, getApp }) => {
      if (getApps().length) return getApp();
      return initializeApp({
        apiKey: config.apiKey,
        authDomain: config.authDomain,
        projectId: config.projectId,
        appId: config.appId,
      });
    });
  }
  return appPromise;
}

function mapUser(user: {
  uid: string;
  displayName: string | null;
  email: string | null;
  photoURL: string | null;
}): AuthUser {
  return {
    uid: user.uid,
    name: user.displayName || user.email?.split("@")[0] || "Buyer",
    email: user.email,
    photoURL: user.photoURL,
  };
}

export async function watchAuth(callback: (user: AuthUser | null) => void): Promise<() => void> {
  if (!firebaseEnabled) {
    callback(null);
    return () => undefined;
  }
  try {
    const [{ onAuthStateChanged }, auth] = await Promise.all([
      import("firebase/auth"),
      getAuthInstance(),
    ]);
    // Deliver a redirect sign-in result even if the listener misses its first event.
    const redirected = await completeGoogleRedirect();
    if (redirected) callback(redirected);
    return onAuthStateChanged(auth, (user) => callback(user ? mapUser(user) : null));
  } catch {
    callback(null);
    return () => undefined;
  }
}

let authPromise: Promise<Auth> | null = null;

async function getAuthInstance(): Promise<Auth> {
  if (!authPromise) {
    authPromise = Promise.all([import("firebase/auth"), getFirebaseApp()]).then(
      async ([{ getAuth, setPersistence, browserLocalPersistence }, app]) => {
        const auth = getAuth(app);
        try {
          await setPersistence(auth, browserLocalPersistence);
        } catch {
          // Fall back to Firebase's default persistence.
        }
        return auth;
      },
    );
  }
  return authPromise;
}

export async function signInWithGoogle(): Promise<AuthUser | null> {
  const { GoogleAuthProvider, signInWithRedirect } = await import("firebase/auth");
  const auth = await getAuthInstance();
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });
  // Let the app start auth immediately when Google returns, instead of waiting
  // for the new-visitor delay to expire.
  localStorage.setItem("checkmoto.authHint", "1");
  await signInWithRedirect(auth, provider);
  return null;
}

export async function signInWithGooglePopup(): Promise<AuthUser | null> {
  const { GoogleAuthProvider, signInWithPopup } = await import("firebase/auth");
  const auth = await getAuthInstance();
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });
  const result = await signInWithPopup(auth, provider);
  return result.user ? mapUser(result.user) : null;
}

export async function completeGoogleRedirect(): Promise<AuthUser | null> {
  if (!firebaseEnabled) return null;
  try {
    const { getRedirectResult } = await import("firebase/auth");
    const result = await getRedirectResult(await getAuthInstance());
    return result?.user ? mapUser(result.user) : null;
  } catch (err) {
    if (typeof window !== "undefined") {
      sessionStorage.setItem(
        "checkmoto.authError",
        friendlyAuthError(err),
      );
    }
    return null;
  }
}

export async function signInWithEmail(email: string, password: string): Promise<AuthUser> {
  const [{ getAuth, signInWithEmailAndPassword }, app] = await Promise.all([
    import("firebase/auth"),
    getFirebaseApp(),
  ]);
  const result = await signInWithEmailAndPassword(getAuth(app), email, password);
  return mapUser(result.user);
}

export async function signUpWithEmail(email: string, password: string, name: string): Promise<AuthUser> {
  const [{ getAuth, createUserWithEmailAndPassword, updateProfile }, app] = await Promise.all([
    import("firebase/auth"),
    getFirebaseApp(),
  ]);
  const result = await createUserWithEmailAndPassword(getAuth(app), email, password);
  await updateProfile(result.user, { displayName: name.trim() });
  return mapUser(result.user);
}

export async function signOutFirebase(): Promise<void> {
  if (!firebaseEnabled) return;
  const [{ getAuth, signOut }, app] = await Promise.all([import("firebase/auth"), getFirebaseApp()]);
  await signOut(getAuth(app));
  localStorage.removeItem("checkmoto.authHint");
}

export async function getAccessToken(): Promise<string | null> {
  if (!firebaseEnabled) return null;
  const auth = await getAuthInstance();
  const current = auth.currentUser;
  return current ? current.getIdToken() : null;
}

export function friendlyAuthError(error: unknown): string {
  if (typeof error === "string" && error.trim()) return error;
  const code =
    typeof error === "object" && error !== null && "code" in error
      ? String((error as { code?: string }).code || "")
      : "";
  if (code.includes("popup-blocked")) {
    return "Your browser blocked the Google window. Allow pop-ups for this site and try again.";
  }
  if (code.includes("operation-not-allowed")) {
    return "Google sign-in is not enabled for this app yet.";
  }
  if (code.includes("unauthorized-domain")) {
    return "This domain is not authorised for sign-in yet.";
  }
  if (code.includes("network-request-failed")) {
    return "Network problem. Check your connection and try again.";
  }
  if (code.includes("wrong-password") || code.includes("invalid-credential")) {
    return "That email and password do not match.";
  }
  if (code.includes("user-not-found")) {
    return "No account with that email. Create one instead.";
  }
  if (code.includes("email-already-in-use")) {
    return "That email already has an account. Sign in instead.";
  }
  if (code.includes("weak-password")) {
    return "Use at least six characters for the password.";
  }
  return error instanceof Error ? error.message : "Sign-in failed. Try again.";
}
