import CheckMotoApp from "@/components/CheckMotoApp";
import RegisterServiceWorker from "@/components/RegisterServiceWorker";

export default function Page() {
  return (
    <>
      <RegisterServiceWorker />
      <CheckMotoApp />
    </>
  );
}
