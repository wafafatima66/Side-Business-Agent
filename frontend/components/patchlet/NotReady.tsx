import { ONLINE } from "@/lib/api";

export default function NotReady({ who = "Patchlet's people" }: { who?: string }) {
  return <p className="notice bad">Can&apos;t load this.{ONLINE ? " Try again in a minute." : ` ${who} are in the online database. If the online dashboard runs an older version than this one, deploy it first.`}</p>;
}
