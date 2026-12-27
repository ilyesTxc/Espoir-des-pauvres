/** Online help: a few lines per module and the questions that come up most. */

import { Card, PageHeader } from "../components/ui/layout";

const MODULES: [string, string[]][] = [
  [
    "Offers",
    [
      "Record what a donor offers, with one line per kind of object. No reference is typed: references are given when the items enter the stock.",
      "While an offer is in progress you can correct it, then decide: Yes, No or In progress. After Yes, the donor and each carrier must confirm through their personal link.",
      "Items are created when the delivery is confirmed: by a carrier, or by you with “Confirm receipt” when the donor brings them.",
    ],
  ],
  [
    "Stock",
    [
      "The items by storage place. Open an item to see its history, change its place, take it back from a dépôt-vente or redistribute it.",
      "Item sheets and stock sheets can be printed as PDF.",
    ],
  ],
  ["Search", ["Find items by category (its subcategories included), words of the description, or properties such as width > 1. Items that left are never listed."]],
  [
    "Redistributions",
    ["Open an item in stock, choose Redistribute and one of the four destinations. The item is reserved until the receiving party confirms; after that it leaves the stock."],
  ],
  ["Statistics", ["The figures of a year. Tick the parts you want and print them as PDF."]],
  ["Notifications", ["Refusals, confirmed orders, and the links you must pass on yourself (by phone or SMS) to parties without email."]],
  ["Administration", ["For administrators: accounts, categories and other lists, the annual report, backup and restore."]],
];

const QUESTIONS: [string, string][] = [
  ["How long is a confirmation link valid?", "7 days. If someone has not answered by then, the order expires: an offer leaves the list of offers to process, and a reserved item is back in stock."],
  ["What happens when a party refuses?", "An offer goes back to “In progress” so that you can correct it and accept it again. A redistribution is cancelled and the item is back in stock. The reason is in your notifications."],
  ["Why was I logged out?", "A session ends after one hour without activity. Log in again."],
  ["Why can I not log in even with the right password?", "After 5 failed logins in a row, the address is blocked for 15 minutes."],
  ["“This record was changed by someone else”?", "Another member saved it after you opened it. Reload it, check what changed, then make your correction again."],
  ["I forgot my password.", "Ask an administrator to set a new one."],
];

export function Help() {
  return (
    <>
      <PageHeader title="Help" />
      {MODULES.map(([title, lines]) => (
        <Card key={title} title={title}>
          {lines.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </Card>
      ))}
      <Card title="Frequent questions">
        {QUESTIONS.map(([question, answer]) => (
          <details key={question} className="rounded-lg border border-line px-3">
            <summary className="min-h-11 cursor-pointer py-2 font-semibold">{question}</summary>
            <p className="pb-3">{answer}</p>
          </details>
        ))}
      </Card>
    </>
  );
}
