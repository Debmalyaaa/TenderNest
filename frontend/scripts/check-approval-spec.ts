// Run with: npm run check:openui
// Builds approval card specs from sample questions and makes sure OpenUI parses them with zero errors.
import { createParser } from "@openuidev/react-lang";

import { approvalLibrary } from "../src/components/approval/openui-library";
import { buildApprovalCardSpec } from "../src/lib/approval-card-spec";
import type { Question } from "../src/lib/types";

// Text that could break a hand-written spec: quotes, new lines, backslashes, braces, unicode.
const tricky = 'He said "yes".\nSecond line with a backslash \\ and {braces}, [brackets], $dollar and emoji-free unicode: café ₹';

const sampleQuestion: Question = {
  id: 42,
  order_no: 3,
  question_number: "2.1",
  section: "Pricing",
  text: `What is your pricing? ${tricky}`,
  category: "pricing",
  classifier_confidence: 0.95,
  status: "needs_review",
  review_reason: "Tagged: pricing",
  retrieved_matches: [],
  current_answer: null,
  review_options: {
    default_option_id: "custom",
    options: [
      {
        option_id: "past_bid:axis_bank_2024:A1",
        text: tricky,
        source_label: "Past bid: Axis Bank 2024, section A1",
        score: 0.83,
        ref_id: "past_bid:axis_bank_2024:A1",
        client_specific: false,
        other_client_names: ["ICICI Bank"],
      },
      {
        option_id: "ai_draft",
        text: "A draft",
        source_label: "AI draft based on 2 sources",
        score: null,
        ref_id: "",
        client_specific: false,
        other_client_names: [],
      },
    ],
    reference_only: [
      {
        text: "ICICI price is X",
        source_label: "Past bid: ICICI Bank 2025, section F1",
        score: 0.7,
        ref_id: "past_bid:icici_bank_2025:F1",
        client_specific: true,
        other_client_names: [],
      },
    ],
  },
};

// A question with no options at all must also parse.
const emptyQuestion: Question = { ...sampleQuestion, id: 43, review_options: null, review_reason: null, category: null };

const parser = createParser(approvalLibrary.toJSONSchema(), approvalLibrary.root);
let totalErrors = 0;

for (const question of [sampleQuestion, emptyQuestion]) {
  const result = parser.parse(buildApprovalCardSpec(question));
  const rootName = result.root ? result.root.typeName : "none";
  console.log(`question ${question.id}: root=${rootName}, errors=${result.meta.errors.length}`);
  for (const error of result.meta.errors) {
    console.log("  ", JSON.stringify(error));
  }
  totalErrors += result.meta.errors.length;
  if (rootName !== "ApprovalCard") {
    totalErrors += 1;
  }
}

// The tricky text must come back exactly as it went in.
const parsedRoot = parser.parse(buildApprovalCardSpec(sampleQuestion)).root;
const parsedOptions = parsedRoot?.props.options as { text: string; otherClientNames: string[] }[];
if (parsedOptions[0].text !== tricky) {
  console.log("Tricky text did not survive the round trip");
  totalErrors += 1;
}
if (parsedOptions[0].otherClientNames[0] !== "ICICI Bank") {
  console.log("Other client names did not survive the round trip");
  totalErrors += 1;
}

if (totalErrors > 0) {
  console.log(`FAILED with ${totalErrors} problem(s)`);
  process.exit(1);
}
console.log("OK: approval card specs parse with zero errors");
