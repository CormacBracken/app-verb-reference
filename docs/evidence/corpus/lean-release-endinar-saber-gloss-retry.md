# Supplemental gloss review: endiñar and saber

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Scope: targeted gloss follow-up for frozen positions 31 and 93
- Result: **both entries now have sense-aligned glosses for all 263 form cells**

| Position | Verb | Result |
| --- | --- | --- |
| 31 | **endiñar** (`es:entry-04553`) | Narrowed the displayed short meaning to “to hit someone (colloquial)” and supplied `hit someone` inflections. The [RAE Student Dictionary](https://temporalweb.asale.org/diccionario-estudiante/endi%C3%B1ar) defines the transitive colloquial use as giving someone a blow. The record also retains its other source-listed senses, but these are outside the selected cell gloss mapping. Sampled the regular paradigm including `endiño`, `endiñé`, `endiñe`, `endiñá`, *endiñar / endiñando / endiñado*; all 263 form cells now have glosses. |
| 93 | **saber** (`es:entry-08999`) | Added English forms for the factive “know that something is the case” sense, in line with the [RAE Student Dictionary](https://temporalweb.asale.org/diccionario-estudiante/saber), which defines the transitive sense as having knowledge or notice of something. All 263 form cells now have glosses. The source supplies *sabiendo* as a form; its gerund remains visible, but English progressive glosses are inappropriate for this stative sense. Per-use overrides give imperfect cells “knew / used to know” translations. Other senses (“know how to,” “taste,” and “find out”) are explicitly outside the selected short meaning. |

The form-only expander now honors reviewed per-use gloss overrides. A focused unit test verifies that an imperfect override prevents the generic progressive template from producing “was knowing.” Candidate previews for both entries passed the existing mechanical and schema validation with 263/263 form cells glossed. *Saber* is currently the only form-only record with per-use gloss overrides, so there are no additional related records available for a five-entry follow-up check; its original 15 imperfect overrides were all inspected in the generated candidate.
