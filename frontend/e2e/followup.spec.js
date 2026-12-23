import {test, expect} from "@playwright/test";
import {execFileSync} from "node:child_process";

const sourceURL = "https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2026.1848745/full";
const question = "What limitations does the cited 2026 meta-analysis report about the effects of generative AI on university students' learning outcomes? Quote the complete supporting passage from the retrieved source, preserving the original qualifiers, and provide the source URL.";
const passage = "The meta-analysis of university students was limited by heterogeneous study designs and short follow-up periods. The observed learning outcomes may not generalize to other populations, and causal effects remain uncertain.";

function fixtureWithAnswer(invalid = false, sectioned = false) {
  const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python", ["../scripts/export_test_fixture.py"]).toString());
  const source = {id:"S7", title:"Synthetic 2026 meta-analysis fixture", location:sourceURL,
    text:sectioned ? "# Synthetic article\n\n## Summary\n\n" + question +
      "\n\n## Methods\n\n" + Array.from({length:300}, (_,i) => `Extraction record ${i} followed the predefined coding protocol.`).join("\n\n") +
      "\n\n4.3 Limitations of this study\n" + passage + "\n\n## References\n\n" + question : passage,
    kind:"web", provenance:"extracted_page_text"};
  fixture.result.sources = [source];
  fixture.result.report = "## Executive summary\nOFFLINE RETRIEVAL FIXTURE — not the actual article. [S7]\n\n## References\n[S7] Synthetic fixture — <" + sourceURL + ">";
  // Exercise the real retrieval/grounding code while mocking only model output.
  const script = `import sys,json
sys.path.insert(0,'..')
from research_agent.core import Agent,Source
from research_agent.tools import DemoSearch
from research_agent.context import ContextBudget
d=json.load(sys.stdin)
class Reply:
 context_budget=ContextBudget(4096,512)
 def complete(self,*args):
  if d['invalid']: return 'Unsupported claim. [S7]'
  return d['passage']+' [S7]' if d['passage'] in args[1].split('SOURCE DATA:\\n',1)[1] else 'The supplied evidence does not answer this question.'
a=Agent(Reply(),DemoSearch())
try:
 content=a.answer(d['question'],[Source(**d['source'])])
 print(json.dumps({'role':'assistant','content':content,'evidence':a.answer_evidence,'diagnostics':a.answer_diagnostics}))
except ValueError as e:
 print(json.dumps({'detail':str(e),'diagnostics':a.answer_diagnostics}))
`;
  const answer = JSON.parse(execFileSync(process.env.PYTHON || "python", ["-c",script],
    {input:JSON.stringify({source,question,invalid,passage})}).toString());
  return {fixture, answer};
}

test("exact follow-up question retains session ID, complete quote, URL and retrieval diagnostics", async ({page}) => {
  const {fixture,answer} = fixtureWithAnswer();
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({json:fixture}));
  let sent;
  await page.route("**/api/chat", route => {
    sent = route.request().postDataJSON();
    return route.fulfill({json:answer});
  });
  await page.goto(`/research/${fixture.id}`);
  await page.getByRole("textbox",{name:"Follow-up question"}).fill(question);
  await page.getByRole("button",{name:"Send question"}).click();
  await expect(page.locator(".chat-message.assistant")).toContainText(passage);
  expect(sent).toEqual({session_id:fixture.id,question});
  await expect(page.locator(".chat-message.assistant").getByRole("link",{name:sourceURL})).toHaveAttribute("href",sourceURL);
  await page.getByText("Retrieval diagnostics",{exact:true}).click();
  await expect(page.locator(".chat-message.assistant details").last()).toContainText("grounded_quotation");
  await expect(page.locator(".chat-message.assistant details").last()).toContainText("selected_chunks");
  await expect(page.locator(".chat-message.assistant details").last()).toContainText("score");
});

test("limitations follow-up selects the complete authors paragraph before matching metadata at 4K", async ({page}) => {
  const {fixture,answer} = fixtureWithAnswer(false, true);
  expect(answer.diagnostics.decision).toBe("grounded_quotation");
  expect(answer.diagnostics.retrieval.selected_chunks[0].section).toBe("Limitations of this study");
  await page.route(`**/api/research/${fixture.id}`, route => route.fulfill({json:fixture}));
  await page.route("**/api/chat", route => route.fulfill({json:answer}));
  await page.goto(`/research/${fixture.id}`);
  await page.getByRole("textbox",{name:"Follow-up question"}).fill(question);
  await page.getByRole("button",{name:"Send question"}).click();
  await expect(page.locator(".chat-message.assistant")).toContainText(passage);
  await expect(page.locator(".chat-message.assistant").getByRole("link",{name:sourceURL})).toHaveAttribute("href",sourceURL);
  await page.getByText("Retrieval diagnostics",{exact:true}).click();
  await expect(page.locator(".chat-message.assistant details").last()).toContainText("section_intent_then_question_tfidf");
  await expect(page.locator(".chat-message.assistant details").last()).toContainText("intent_priority");
});

test("rejected follow-up exposes diagnostics and preserves failed-chat semantics", async ({page}) => {
  const {fixture,answer} = fixtureWithAnswer(true);
  await page.route(`**/api/research/${fixture.id}`,route => route.fulfill({json:fixture}));
  await page.route("**/api/chat",route => route.fulfill({status:400,json:answer}));
  await page.goto(`/research/${fixture.id}`);
  await page.getByRole("textbox",{name:"Follow-up question"}).fill(question);
  await page.getByRole("button",{name:"Send question"}).click();
  await expect(page.getByText(answer.detail,{exact:true})).toBeVisible();
  await expect(page.locator(".chat-message.assistant")).toHaveCount(0);
  await page.getByText("Retrieval diagnostics",{exact:true}).click();
  await expect(page.locator(".chat-panel details")).toContainText("grounding_rejected");
  await expect(page.getByRole("button",{name:"Send question"})).toBeEnabled();
});
