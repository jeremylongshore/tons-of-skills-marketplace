---
title: "Advanced Tool Use: an introduction"
description: "A short introduction to three Claude API features for agents with many tools: tool search, programmatic tool calling and tool use examples. What each one is for, and where to read the details."
category: "AI Architecture"
featured: false
order: 11
tags: ["tool-use", "tool-search", "orchestration", "agent-architecture", "mcp"]
prerequisites: []
relatedPlaybooks: ["01-multi-agent-rate-limits", "03-mcp-reliability", "09-cost-attribution", "10-progressive-enhancement"]
---

<h2>What this page is</h2>

<p>This is a short introduction, not a full playbook. It names three Claude API features that matter once an agent has more tools than fit comfortably in its context, says what each is for, and points to the documentation that owns the details. It contains no benchmark figures: measure on your own workload.</p>

<h2>The three problems</h2>

<p>An agent with a large tool library runs into three separate costs:</p>

<ul>
<li><strong>Tool definitions fill the context.</strong> Every tool's name, description and schema is sent with the request, whether or not the tool is used.</li>
<li><strong>Intermediate results fill the context.</strong> When each tool result passes through the model, large payloads are paid for even if only a summary was needed.</li>
<li><strong>Each step is a model call.</strong> A workflow of twenty tool calls made one at a time is twenty round trips.</li>
</ul>

<h2>The three features</h2>

<ul>
<li><strong>Tool search</strong> lets the model look up tools when it needs them, so the full library does not have to be loaded up front.</li>
<li><strong>Programmatic tool calling</strong> lets the model write code that calls tools and processes their results, so intermediate data stays out of the context and several calls can run in one step.</li>
<li><strong>Tool use examples</strong> attach worked examples to a tool definition, so the model sees how parameters are meant to be filled in, beyond what a schema can say.</li>
</ul>

<p>Availability, model support and exact request shapes change. Read the current <a href="https://docs.claude.com/en/docs/agents-and-tools/tool-use/overview">tool use documentation</a> before building on any of them.</p>

<h2>When to reach for them</h2>

<ul>
<li>You connect several MCP servers and the tool list has become a large share of every request.</li>
<li>Your agent fetches large records and uses only a few fields from each.</li>
<li>Tool calls fail on malformed parameters even though the schema is correct.</li>
</ul>

<p>If none of those describes your agent, plain tool use is simpler and easier to debug.</p>

<h2>Related playbooks</h2>

<ul>
<li><a href="/playbooks/01-multi-agent-rate-limits/">Multi-Agent Rate Limits</a>: coordinate tool calls across concurrent agents.</li>
<li><a href="/playbooks/03-mcp-reliability/">MCP Server Reliability</a>: keep the tool backends up.</li>
<li><a href="/playbooks/09-cost-attribution/">Cost Attribution System</a>: track token use per feature, which is how you measure whether any of this helped.</li>
<li><a href="/playbooks/10-progressive-enhancement/">Progressive Enhancement</a>: roll new features out safely.</li>
</ul>
