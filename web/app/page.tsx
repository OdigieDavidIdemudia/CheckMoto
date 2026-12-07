import CheckMotoApp from "@/components/CheckMotoApp";
import InstallPrompt from "@/components/InstallPrompt";
import RegisterServiceWorker from "@/components/RegisterServiceWorker";

export default function Page() {
  return (
    <>
      <RegisterServiceWorker />
      <CheckMotoApp />
      <InstallPrompt />
    </>
  );
}
