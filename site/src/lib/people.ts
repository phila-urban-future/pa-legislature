// People whose service is split across two member records, because palegis printed them differently before and after a
// change of chamber, district or name. Matched by hand on name, party and dates; a shared surname alone isn't enough
// (Don and Martina White, Sandra and Abby Major and others are different people).
import { type Member, getStore } from "./data";

const SPLIT: [string, string][] = [
  // House, then Senate
  ["brown_h189", "brown_rosemary"], ["comitta_h156", "comitta"], ["culver_schlegel", "culver"], ["dush_h66", "dush"],
  ["farry_h142", "farry"], ["flynn_h113", "flynn"], ["keefer_h92", "keefer"], ["killion", "killion_s9"], ["kim_h103", "kim"],
  ["pennycuick_h147", "pennycuick"], ["phillips_hill_h93", "phillips_hill"], ["pisciottano_h38", "pisciottano"],
  ["regan_h92", "regan"], ["rothman_h87", "rothman"], ["sabatina", "sabatina_s5"], ["santarsiero_h31", "santarsiero"], ["ward_h80", "ward_judy"],
  // House throughout: a renumbered district or a changed name
  ["bernstine_h10", "bernstine"], ["bonner_h8", "bonner"], ["cook_h49", "cook"], ["krueger_braneky", "krueger"],
  ["mackenzie_h134", "mackenzie_h187"], ["schweyer_h22", "schweyer"], ["wentling_h17", "wentling"],
];
/** The same person's other record, if their service is split in two. */
export function otherRecord(id: string): Member | undefined {
  const pair = SPLIT.find((p) => p.includes(id));
  return pair && getStore().members.get(pair[0] === id ? pair[1] : pair[0]);
}
