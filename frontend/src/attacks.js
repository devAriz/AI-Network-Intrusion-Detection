// The Attack Statistics page's numbers and words. The numbers come from overview.json
// (attack_stats: copied from evaluation.json by export_overview_data.py and recounted from
// heldout_predictions.csv by verify_overview_data.py). Nothing here runs a model.
import { ATTACK_STATS, HELDOUT_SET } from "./overview.js";

export const FEW_RECORDS = 10; // below this, one record more or less changes a share a lot

// The four kinds of attack in NSL-KDD (KDD Cup 1999 attack categories), in plain words.
export const CATEGORY_INFO = {
  Probe: { name: "Probe", kind: "probes", meaning: "scanning to find machines and open services" },
  R2L: { name: "R2L, remote to local", kind: "remote-to-local (R2L) attacks",
    meaning: "unauthorised use of a machine from another computer, such as guessing passwords or misusing a file server" },
  DoS: { name: "DoS, denial of service", kind: "denial-of-service (DoS) attacks",
    meaning: "flooding or crashing a machine so real users can't use it" },
  U2R: { name: "U2R, user to root", kind: "user-to-root (U2R) attacks",
    meaning: "someone with an account trying to become administrator" },
};

// What each attack is. The first ten are the explanations in app.py (ATTACK_EXPLANATIONS).
export const ATTACK_INFO = {
  warezclient: "Downloading illegally shared files from an FTP server. The byte counts look like an ordinary file transfer.",
  nmap: "A network scan with the nmap tool. Each probe is tiny and short, like normal traffic.",
  guess_passwd: "Repeatedly guessing a password. Each try looks like a short, normal login.",
  satan: "An automated scanner looking for weaknesses.",
  buffer_overflow: "Sending oversized input to take over a program. It happens inside a normal-looking session.",
  ipsweep: "Pinging many addresses to find which machines are switched on.",
  warezmaster: "Uploading illegally shared files to an FTP server.",
  back: "A web-server attack that sends huge requests.",
  teardrop: "Sending broken, overlapping packet fragments.",
  portsweep: "Checking many ports to see which services are open.",
  pod: "The \"ping of death\": an oversized ping meant to crash the machine that receives it.",
  loadmodule: "Misusing a system program (loadmodule) to gain administrator rights.",
  perl: "Using a bug in suidperl, a version of Perl that runs with extra rights, to gain administrator rights.",
  rootkit: "Installing hidden tools that keep administrator access.",
  phf: "Using a flaw in an old web script (phf) to run commands on the server.",
  ftp_write: "Writing files through a badly configured FTP server to get in.",
  multihop: "Breaking into one machine and using it to reach another.",
  imap: "Taking over a mail server through a flaw in its IMAP service.",
  spy: "An intruder who stays hidden on a machine to collect information.",
  neptune: "A SYN flood: many half-opened connections that fill up a server.",
  smurf: "A flood of ping replies aimed at one victim.",
  land: "A packet that names the target as its own sender, which crashed some old systems.",
};

export const TOTAL_ATTACKS = HELDOUT_SET.attacks;

// The attack types, largest first, each with this model's caught count.
export function typesFor(modelId) {
  return ATTACK_STATS.types.map((t) => ({ ...t, caughtNow: t.caught[modelId] }));
}

// The four categories, largest first, each with its types and totals for this model.
export function categoriesFor(modelId) {
  const byCategory = new Map();
  for (const t of typesFor(modelId)) {
    if (!byCategory.has(t.category)) byCategory.set(t.category, { id: t.category, total: 0, caughtNow: 0, types: [] });
    const c = byCategory.get(t.category);
    c.total += t.total;
    c.caughtNow += t.caughtNow;
    c.types.push(t);
  }
  return [...byCategory.values()].sort((a, b) => b.total - a.total || a.id.localeCompare(b.id));
}

// Types this model caught none of, largest first.
export const neverCaught = (modelId) => typesFor(modelId).filter((t) => t.caughtNow === 0);

export const findType = (name) => ATTACK_STATS.types.find((t) => t.attack_type === name) ?? ATTACK_STATS.types[0];
