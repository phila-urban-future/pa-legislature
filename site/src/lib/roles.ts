// What a leadership post does, and how it shapes the numbers on a member's page.
import { type Post, leadership } from "./data";

export const caucusName = (p: Post) => p.caucus.replace(/ \((majority|minority)\)/, "");
const inMajority = (p: Post) => /\(majority\)/.test(p.caucus);

/** One member's posts in a session, leadership before committees. */
export function postsOf(id: string, session?: string): Post[] {
  return leadership().filter((p) => p.member_id === id && (!session || p.session_year === session))
    .sort((a, b) => b.session_year.localeCompare(a.session_year) || Number(isCommittee(a)) - Number(isCommittee(b)) || Number(/Vice/.test(a.role)) - Number(/Vice/.test(b.role)) || a.role.localeCompare(b.role));
}
export const isCommittee = (p: Post) => / (Majority|Minority) (Vice )?Chair$/.test(p.role);

/** Plain-language job description, or undefined for posts that don't change how to read the numbers. */
export function job(p: Post): string | undefined {
  const r = p.role;
  if (/^Speaker/.test(r)) return "Presides over the House, sends each bill to a committee and is elected by all its members. Much of a Speaker's influence is over other members' bills, which these numbers don't show.";
  if (/^President Pro Tem/.test(r)) return "The Senate's top officer: presides when the lieutenant governor is away, sends bills to committees and names the committee chairs. Much of that influence is over other senators' bills, which these numbers don't show.";
  if (/^Majority Leader/.test(r)) return "Runs the majority's agenda on the floor, including which bills come up for a vote. Much of that work moves other members' bills, which these numbers don't show.";
  if (/^Minority Leader/.test(r)) return "Leads the minority party on the floor and in negotiations. The majority decides which bills get a vote, so few of the leader's own bills are likely to move.";
  if (/Whip$/.test(r)) return "Counts votes and rounds up support for the caucus's position. That work doesn't show up in a count of sponsored bills.";
  if (/^Appropriations/.test(r) && !/Vice/.test(r)) return inMajority(p)
    ? "Leads the committee that handles the state budget and reviews what bills would cost. The yearly budget bills usually carry the chair's name, so they're left out of the score and rank here."
    : "The minority party's lead on the state budget. The post comes with sponsoring budget bills, so they're left out of the score and rank here.";
  if (/ Majority Chair$/.test(r)) return "Decides which bills the committee takes up, including other members'. The numbers here count only the bills with this member's own name on them.";
  if (/ Minority Chair$/.test(r)) return "Leads the minority party's members on the committee. The majority chair decides which bills it takes up.";
  return undefined;
}
