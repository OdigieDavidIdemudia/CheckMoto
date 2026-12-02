import type { FirebaseApp } from "firebase/app";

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
    const [{ getAuth, onAuthStateChanged }, app] = await Promise.all([
      import("firebase/auth"),
      getFirebaseApp(),
    ]);
    // Deliver a redirect sign-in result even if the listener misses its first event.
    const redirected = await completeGoogleRedirect();
    if (redirected) callback(redirected);
    return onAuthStateChanged(getAuth(app), (user) => callback(user ? mapUser(user) : null));
  } catch {
    callback(null);
    return () => undefined;
  }
}

async function getAuthInstance() {
  const [{ getAuth }, app] = await Promise.all([import("firebase/auth"), getFirebaseApp()]);
  return getAuth(app);
}

export async function signInWithGoogle(): Promise<AuthUser | null> {
  const { GoogleAuthProvider, signInWithRedirect } = await import("firebase/auth");
  const auth = await getAuthInstance();
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });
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
        err instanceof Error ? err.message : "Google sign-in failed.",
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
}

export async function getAccessToken(): Promise<string | null> {
  if (!firebaseEnabled) return null;
  const [{ getAuth }, app] = await Promise.all([import("firebase/auth"), getFirebaseApp()]);
  const current = getAuth(app).currentUser;
  return current ? current.getIdToken() : null;
}
