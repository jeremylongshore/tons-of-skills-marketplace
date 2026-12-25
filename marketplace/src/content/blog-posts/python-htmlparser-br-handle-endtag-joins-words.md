---
title: "Python HTMLParser Joins Words at br? Check handle_endtag"
description: "Python's HTMLParser never calls handle_endtag for a plain br tag. A newline added there is lost and words in HTML email join. Add it in handle_starttag."
date: "2026-12-24"
tags: ["python", "email", "testing", "debugging"]
featured: false
canonical: "https://startaitools.com/posts/python-htmlparser-br-handle-endtag-joins-words/"
---
If your extractor turns HTML email into plain text, a line break can vanish and fuse two words while every test stays green. This post shows how that happened in one Python app, the few lines that fix it, and five short inputs to check your own extractor.

Replies that arrived only as HTML lost their line breaks. "Hello" and "I withdraw my application." came out as "HelloI withdraw my application.", and a rule looking for a whole-word "I" found nothing.

## What the app does

The app is a Django service that handles onboarding applications. It reads replies from a mailbox, turns each one into plain text, and looks for a few things automatically. The most important is a clear statement that someone is withdrawing. That matcher is a whole-word regular expression, meaning it needs a word boundary before the word it matches. It runs sentence by sentence. In "HelloI", there is no boundary before the "I", so the match fails.

The plain-text part of a mail is preferred. The HTML part is used only when there is no usable plain text. So the bug only touched HTML-only replies.

On 2026-12-24 the production system had 284 mails from people. Eleven were HTML only, and eight of those had joined words. Nothing in the record says a real withdrawal was missed. The change's own description says only that a whole-word search "could miss it".

## The extractor looked handled

The extractor subclassed Python's built-in `HTMLParser`, a parser that calls a method for each piece of markup it reads. The relevant part of the old version, shortened:

```python
def handle_endtag(self, tag):
    if tag in ("p", "br", "div", "li", "tr"):
        self.out.append("\n")
```

The list names `br`, so it reads as handled. The code was there from the first version of the mail collector on 2026-10-12. A reviewing agent spotted the joined words on 2026-12-24 while reading a different change.

The question is which method the parser calls. Python 3.12.3 answers it like this:

```text
<br>    handle_starttag
<br/>   handle_starttag, then handle_endtag
</br>   handle_endtag
```

The [html.parser documentation](https://docs.python.org/3/library/html.parser.html) covers the middle case: for an XHTML-style empty tag, the default `handle_startendtag` "simply calls handle_starttag() and handle_endtag()". So mail written with `<br/>` came out right, and mail written with a plain `<br>` lost the break.

Nested blocks had a second version of the problem. The old code broke the line only where a `div` ended, so `Hello<div>I withdraw` was joined as well.

## The fix

Break on the start tag for `br`, on both ends of a block, and put a space after a table cell. This is a minimal version I wrote and ran for this post, not the app's code:

```python
from html.parser import HTMLParser

BLOCKS = {"p", "div", "li", "tr", "blockquote", "h1", "h2", "h3"}

class ReplyText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def newline(self):
        if self.out and self.out[-1] != "\n":
            self.out.append("\n")

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.out.append("\n")
        elif tag in BLOCKS:
            self.newline()

    def handle_endtag(self, tag):
        if tag in BLOCKS or tag == "br":
            self.newline()
        elif tag in ("td", "th"):
            self.out.append(" ")

    def handle_data(self, data):
        self.out.append(data)
```

Feed it the HTML, call `close()`, and join `out`. `newline()` does nothing right after a break, so `<br/>` still counts once. The app's extractor also skips script and style, keeps link targets, knows more block tags, and drops line ends in the HTML source that sit beside a break.

BeautifulSoup joins the same words. With bs4 4.13.5, `get_text()` on `Yes<br>I confirm` returns `YesI confirm`. Passing `"\n"` as the separator splits that one, but the separator goes between every text node, so `With<b>draw</b>` is split too.

## The tests agreed with the bug

Two existing tests expected the joined text. One carried the comment `# the glued text is what is stored today`. They described what the code did, so they passed. The write-up of the change names what would have caught it earlier: a test with a reply that has only a formatted version, written the way common mail programs write it.

The new parametrized test has 16 HTML inputs, each with the lines its reader saw. One of them, `With<b>draw</b> it`, must stay one word. That case guards against a fix that splits too much.

## Five inputs to check your extractor

Four of these broke here and one never did. Outputs are from the app's old and new code on Python 3.12.3:

| Shape | Input | Old | New |
|---|---|---|---|
| Plain br | `Yes<br>I confirm` | `YesI confirm` | `Yes\nI confirm` |
| Self-closed br | `Yes<br/>I confirm` | `Yes\nI confirm` | `Yes\nI confirm` |
| Nested div | `Hello<div>I withdraw my application.</div>` | `HelloI withdraw my application.\n` | `Hello\nI withdraw my application.\n` |
| Heading | `<h2>Title</h2>Body` | `TitleBody` | `Title\nBody` |
| Table cells | `<table><tr><td>Name</td><td>Value</td></tr></table>` | `NameValue\n` | `Name Value\n` |

The second row shows how this could go unnoticed: `<br/>` gave the right answer all along.

## Downstream rules that depend on the join

The same text goes through rules that remove personal links and passwords quoted back from old mails before anything is stored. Those patterns were written against the joined layout, so the extra line breaks can get in their way.

The old and new rules were compared on 14,630 generated layouts of a quoted password or link. The new rule hides more in 2,806 and hides less in 147. In all 147, a link is cut by two line breaks or by a table cell border, a layout that has not been seen from a mail program.

The first correction of the password rule was too wide and would have removed ordinary words. An independent reviewing agent, one that had not written the change, caught it. The write-up says a list of ordinary sentences, checked before the rule was written, would have shown that at once.

## Where it stands

The change merged on the evening of 2026-12-24, local time, and went live early the next morning. It adds 434 lines and removes 61 across 10 files, tests and documents included.

The eight stored mails keep their joined words, because earlier decisions rest on the text as it was read then. Each stored text carries the version number of the rule that made it, and this change raised it from 2 to 3.

A line end inside a paragraph of the HTML source still comes out as a line break, although a reader would have seen a space. That difference stays.

The code and tests are in [catalyst-onboarding-v2 pull request 381](https://github.com/intent-solutions-io/catalyst-onboarding-v2/pull/381).

## Use this

- Run your extractor on the five inputs above. If `<br>` and `<br/>` give different output, your end-tag handler is doing work that the start handler should do.
- Put the `br` newline in `handle_starttag`, and break the line at both the start and the end of block tags.
- Grep your rules and tests for patterns and expected strings that assume the joined text, and correct them in the same change.

## Related Posts

- [Rebuilding a mail reply copy loop inside the IMAP poller.](https://startaitools.com/posts/moved-the-reply-loop-in-app-when-sieve-died/)
- [The SMTP phase reached, not the reply code, decides whether a retry is safe.](https://startaitools.com/posts/smtp-phase-not-reply-code-decides-if-you-can-retry/)
- [A message id migration made two archived mails claim one identity.](https://startaitools.com/posts/graph-id-migration-collides-with-archived-mail/)
