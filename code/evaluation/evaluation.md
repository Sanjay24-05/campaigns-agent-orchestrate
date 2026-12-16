# Evaluation report

Output: `output_v2.csv` · cases: 500 · PASS 396 · WARN 104 · FAIL 0

Checks are an independent re-implementation from the raw sqlite files (no agent code imported).
- **Evidence**: cited IDs exist, scopes belong to the case, no post-cutoff report cited as used, trace shows a retrieval step covering cited records, brief cited.
- **Reasoning**: CPO and secondary rates recomputed from raw reports match, meets_limit consistent, analyzed comparisons match ab_tests arms, proposed-test cost = 2 arms + fees and available = budget − rollout.
- **Decision**: funded scopes eligible and in-case, secondary settled and within limit (recomputed), scope caps and ad limits respected, budget reconciles.

LLM judge (WARN-only): 500 of 500 cases judged (groq/openai/gpt-oss-20b, groq/qwen/qwen3.8-27b); flagged claims appear as Reasoning WARN.

**What this evaluator cannot verify**
- Prose quality beyond the checks above: it confirms that rationale numbers and IDs are consistent with the structured fields (and the optional LLM judge flags unsupported claims, WARN-only), not that the explanation is the clearest or most persuasive one.
- Interpretation of the request: rule slots the agent's LLM extracted (minimum outcomes, signed values, shared caps, test terms, overrides) are taken as given; a misread question that still yields a self-consistent plan passes.
- Creative judgments: clearance verdicts and creative suggestions are checked for a verbatim quote or a checkable reference, not for whether the creative actually meets the requirement or would perform better.
- Untested assumptions shared with the agent, which no raw-data check can confirm: a null `max_spend_usd` means no scope cap (not zero); `max_confirmed_outcomes` ranks by outcomes per dollar; settled deliveries of an ad × scope are pooled while pending ones are excluded (and any pending secondary makes the pair pending); ad-limit capacity in units is priced at the pooled historical cost per outcome.
- Media evidence: 12 of 28 videos have OCR text but no scene description, so requirements about non-text visuals in those videos cannot be confirmed either way.

Cases with a FAIL by group: {'Evidence': 0, 'Reasoning': 0, 'Decision': 0}
Sample allocation agreement is checked by `code/tests/check_samples.py` (37 cases).

| case_id | verdict | Evidence | Reasoning | Decision |
|---|---|---|---|---|
| case_36 | PASS | ok | ok | ok |
| case_37 | PASS | ok | ok | ok |
| case_38 | PASS | ok | ok | ok |
| case_41 | PASS | ok | ok | ok |
| case_43 | PASS | ok | ok | ok |
| case_44 | WARN | ok | WARN: LLM judge: The rationale claims ad_50 meets the objective of maximizing net value with a 'signed contribution of $22 per qualifying unit', but the structured metrics show  | ok |
| case_46 | PASS | ok | ok | ok |
| case_47 | PASS | ok | ok | ok |
| case_48 | PASS | ok | ok | ok |
| case_49 | PASS | ok | ok | ok |
| case_50 | PASS | ok | ok | ok |
| case_52 | PASS | ok | ok | ok |
| case_54 | PASS | ok | ok | ok |
| case_55 | PASS | ok | ok | ok |
| case_57 | PASS | ok | ok | ok |
| case_58 | PASS | ok | ok | ok |
| case_59 | PASS | ok | ok | ok |
| case_60 | PASS | ok | ok | ok |
| case_61 | PASS | ok | ok | ok |
| case_62 | PASS | ok | ok | ok |
| case_63 | PASS | ok | ok | ok |
| case_64 | PASS | ok | ok | ok |
| case_65 | PASS | ok | ok | ok |
| case_67 | PASS | ok | ok | ok |
| case_68 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_70 | PASS | ok | ok | ok |
| case_71 | PASS | ok | ok | ok |
| case_72 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_73 | WARN | ok | WARN: LLM judge: The rationale states that ad_135 is funded because its cost per outcome ($4.91) meets the objective, implying it is superior or the only valid option. However,  | ok |
| case_74 | PASS | ok | ok | ok |
| case_75 | PASS | ok | ok | ok |
| case_76 | PASS | ok | ok | ok |
| case_77 | PASS | ok | ok | ok |
| case_78 | PASS | ok | ok | ok |
| case_80 | PASS | ok | ok | ok |
| case_81 | PASS | ok | ok | ok |
| case_82 | PASS | ok | ok | ok |
| case_83 | PASS | ok | ok | ok |
| case_85 | PASS | ok | ok | ok |
| case_86 | PASS | ok | ok | ok |
| case_87 | PASS | ok | ok | ok |
| case_88 | PASS | ok | ok | ok |
| case_89 | PASS | ok | ok | ok |
| case_90 | PASS | ok | ok | ok |
| case_91 | PASS | ok | ok | ok |
| case_93 | PASS | ok | ok | ok |
| case_94 | PASS | ok | ok | ok |
| case_99 | PASS | ok | ok | ok |
| case_100 | PASS | ok | ok | ok |
| case_101 | PASS | ok | ok | ok |
| case_102 | PASS | ok | ok | ok |
| case_103 | WARN | ok | WARN: LLM judge: The rationale states ad_55 was 'ranked by cost_per_outcome', but the structured metrics show ad_54 and ad_55 have identical cost_per_outcome values (13.15 USD).<br>WARN: LLM judge: The rationale claims '$22 stays unallocated because caps, ad limits or evidence do not support more spend', but ad_54 has confirmed metrics that meet both the p | ok |
| case_106 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_107 | PASS | ok | ok | ok |
| case_109 | PASS | ok | ok | ok |
| case_111 | PASS | ok | ok | ok |
| case_112 | PASS | ok | ok | ok |
| case_113 | PASS | ok | ok | ok |
| case_114 | PASS | ok | ok | ok |
| case_115 | PASS | ok | ok | ok |
| case_116 | PASS | ok | ok | ok |
| case_117 | PASS | ok | ok | ok |
| case_118 | PASS | ok | ok | ok |
| case_119 | PASS | ok | ok | ok |
| case_121 | PASS | ok | ok | ok |
| case_122 | PASS | ok | ok | ok |
| case_123 | PASS | ok | ok | ok |
| case_124 | PASS | ok | ok | ok |
| case_126 | PASS | ok | ok | ok |
| case_127 | PASS | ok | ok | ok |
| case_128 | PASS | ok | ok | ok |
| case_129 | PASS | ok | ok | ok |
| case_131 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_132 | PASS | ok | ok | ok |
| case_133 | PASS | ok | ok | ok |
| case_134 | PASS | ok | ok | ok |
| case_135 | PASS | ok | ok | ok |
| case_138 | PASS | ok | ok | ok |
| case_139 | PASS | ok | ok | ok |
| case_140 | PASS | ok | ok | ok |
| case_141 | PASS | ok | ok | ok |
| case_142 | PASS | ok | ok | ok |
| case_143 | PASS | ok | ok | ok |
| case_145 | WARN | ok | WARN: LLM judge: The rationale states ad_93 is excluded because it is 'not a listed full-budget block', but the structured fields do not contain any information about 'full-budg | ok |
| case_147 | PASS | ok | ok | ok |
| case_148 | WARN | ok | WARN: LLM judge: The rationale claims the remaining $60 is left unallocated 'due to the budget cap', but the total budget is $120 and only $60 is allocated. There is no indicati | ok |
| case_149 | WARN | ok | WARN: LLM judge: The rationale claims ad_131 provides 'the required minimum of 8 confirmed outcomes (19 outcomes)', but the structured fields do not contain any data regarding t | ok |
| case_150 | PASS | ok | ok | ok |
| case_151 | PASS | ok | ok | ok |
| case_152 | PASS | ok | ok | ok |
| case_153 | PASS | ok | ok | ok |
| case_155 | PASS | ok | ok | ok |
| case_156 | PASS | ok | ok | ok |
| case_157 | PASS | ok | ok | ok |
| case_158 | PASS | ok | ok | ok |
| case_160 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_161 | PASS | ok | ok | ok |
| case_162 | PASS | ok | ok | ok |
| case_164 | PASS | ok | ok | ok |
| case_165 | PASS | ok | ok | ok |
| case_166 | PASS | ok | ok | ok |
| case_168 | PASS | ok | ok | ok |
| case_169 | PASS | ok | ok | ok |
| case_170 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_171 | PASS | ok | ok | ok |
| case_172 | PASS | ok | ok | ok |
| case_173 | PASS | ok | ok | ok |
| case_175 | PASS | ok | ok | ok |
| case_176 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_177 | WARN | ok | WARN: LLM judge: The rationale cites a 'CPO 5.44' for ad_50, but the structured metrics show a 'net_value_per_dollar' of 3.78. The metric name and value do not match the structu | ok |
| case_178 | PASS | ok | ok | ok |
| case_179 | PASS | ok | ok | ok |
| case_180 | WARN | ok | WARN: LLM judge: The rationale cites a 'CPO of 5.01' for ad_50, but the structured metrics show a 'net_value_per_dollar' of 4.18. The metric name and value do not match the stru | ok |
| case_182 | PASS | ok | ok | ok |
| case_183 | PASS | ok | ok | ok |
| case_184 | PASS | ok | ok | ok |
| case_188 | PASS | ok | ok | ok |
| case_189 | PASS | ok | ok | ok |
| case_190 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_191 | PASS | ok | ok | ok |
| case_192 | PASS | ok | ok | ok |
| case_193 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_195 | PASS | ok | ok | ok |
| case_196 | PASS | ok | ok | ok |
| case_197 | PASS | ok | ok | ok |
| case_198 | PASS | ok | ok | ok |
| case_199 | PASS | ok | ok | ok |
| case_200 | PASS | ok | ok | ok |
| case_201 | PASS | ok | ok | ok |
| case_202 | WARN | ok | WARN: LLM judge: The rationale claims ad_11 has a 'cost per outcome (7.87)', but the structured metrics for ad_11 show 'confirmed_outcomes' with a value of 75 (count), not a cos | ok |
| case_205 | PASS | ok | ok | ok |
| case_207 | WARN | ok | WARN: LLM judge: The rationale states the allocations stay within a 'shared cap of $105', but the total budget is $120 and the sum of allocations ($70 + $35 = $105) plus unalloc | ok |
| case_208 | PASS | ok | ok | ok |
| case_209 | PASS | ok | ok | ok |
| case_210 | PASS | ok | ok | ok |
| case_211 | PASS | ok | ok | ok |
| case_212 | PASS | ok | ok | ok |
| case_213 | PASS | ok | ok | ok |
| case_214 | PASS | ok | ok | ok |
| case_215 | PASS | ok | ok | ok |
| case_216 | PASS | ok | ok | ok |
| case_217 | PASS | ok | ok | ok |
| case_218 | PASS | ok | ok | ok |
| case_219 | PASS | ok | ok | ok |
| case_221 | WARN | ok | WARN: LLM judge: The rationale claims the shared cap is $115, but the structured fields show a total budget of $130 and an unallocated amount of $15, implying the cap or limit i | ok |
| case_222 | WARN | ok | WARN: LLM judge: The rationale states ad_50 meets the 'net_value objective (cost_per_outcome $8.84)', but the structured fields show the primary metric for ad_50 is 'net_value_p | ok |
| case_224 | PASS | ok | ok | ok |
| case_225 | PASS | ok | ok | ok |
| case_226 | PASS | ok | ok | ok |
| case_227 | WARN | ok | WARN: LLM judge: The rationale states ad_124 meets the 'net_value objective (cost_per_outcome $7.85)', but the structured fields show the primary metric for ad_124 is 'net_value | ok |
| case_228 | PASS | ok | ok | ok |
| case_229 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_231 | PASS | ok | ok | ok |
| case_232 | PASS | ok | ok | ok |
| case_233 | PASS | ok | ok | ok |
| case_234 | PASS | ok | ok | ok |
| case_235 | PASS | ok | ok | ok |
| case_236 | PASS | ok | ok | ok |
| case_237 | PASS | ok | ok | ok |
| case_238 | PASS | ok | ok | ok |
| case_240 | PASS | ok | ok | ok |
| case_241 | PASS | ok | ok | ok |
| case_242 | PASS | ok | ok | ok |
| case_243 | PASS | ok | ok | ok |
| case_244 | PASS | ok | ok | ok |
| case_245 | PASS | ok | ok | ok |
| case_246 | PASS | ok | ok | ok |
| case_247 | PASS | ok | ok | ok |
| case_249 | PASS | ok | ok | ok |
| case_250 | PASS | ok | ok | ok |
| case_251 | PASS | ok | ok | ok |
| case_253 | PASS | ok | ok | ok |
| case_254 | PASS | ok | ok | ok |
| case_255 | PASS | ok | ok | ok |
| case_256 | PASS | ok | ok | ok |
| case_257 | PASS | ok | ok | ok |
| case_258 | PASS | ok | ok | ok |
| case_260 | PASS | ok | ok | ok |
| case_261 | PASS | ok | ok | ok |
| case_263 | PASS | ok | ok | ok |
| case_264 | PASS | ok | ok | ok |
| case_265 | PASS | ok | ok | ok |
| case_266 | PASS | ok | ok | ok |
| case_267 | PASS | ok | ok | ok |
| case_268 | PASS | ok | ok | ok |
| case_270 | PASS | ok | ok | ok |
| case_272 | PASS | ok | ok | ok |
| case_273 | PASS | ok | ok | ok |
| case_274 | PASS | ok | ok | ok |
| case_275 | PASS | ok | ok | ok |
| case_276 | PASS | ok | ok | ok |
| case_277 | PASS | ok | ok | ok |
| case_281 | PASS | ok | ok | ok |
| case_282 | WARN | ok | WARN: LLM judge: The rationale states ad_34 is excluded as 'not a listed full-budget block', but the structured fields do not contain any field indicating block status or exclus | ok |
| case_283 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_285 | PASS | ok | ok | ok |
| case_287 | PASS | ok | ok | ok |
| case_288 | PASS | ok | ok | ok |
| case_289 | PASS | ok | ok | ok |
| case_290 | PASS | ok | ok | ok |
| case_291 | PASS | ok | ok | ok |
| case_293 | PASS | ok | ok | ok |
| case_294 | PASS | ok | ok | ok |
| case_295 | PASS | ok | ok | ok |
| case_296 | WARN | ok | WARN: LLM judge: The rationale claims ad_124 yields '$25 per qualifying unit × 192 outcomes', but the structured metrics only provide 'net_value_per_dollar' (3.4) and do not con<br>WARN: LLM judge: The rationale states ad_123 has a 'lower CPO', but the objective is 'net_value' and the metric is 'net_value_per_dollar'; CPO (Cost Per Outcome) is not the metr | ok |
| case_297 | WARN | ok | WARN: LLM judge: The rationale excludes scope_832 candidates due to 'closed caps', but the structured fields do not contain any information about caps or their status; this reas | ok |
| case_298 | WARN | ok | WARN: LLM judge: The rationale states ad_34 delivers '13 confirmed outcomes (≥ 11 required)', but the structured metrics for ad_34 only show 'cost_per_outcome' and 'eligible_cas | ok |
| case_299 | PASS | ok | ok | ok |
| case_300 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_302 | PASS | ok | ok | ok |
| case_303 | PASS | ok | ok | ok |
| case_304 | WARN | ok | WARN: LLM judge: The rationale states the primary metric is 'CPO $4.71', but the structured fields show the primary metric is 'net_value_per_dollar' with a value of 7.93. The me | ok |
| case_305 | PASS | ok | ok | ok |
| case_306 | PASS | ok | ok | ok |
| case_307 | PASS | ok | ok | ok |
| case_308 | PASS | ok | ok | ok |
| case_309 | PASS | ok | ok | ok |
| case_311 | PASS | ok | ok | ok |
| case_312 | PASS | ok | ok | ok |
| case_313 | PASS | ok | ok | ok |
| case_314 | PASS | ok | ok | ok |
| case_315 | PASS | ok | ok | ok |
| case_316 | PASS | ok | ok | ok |
| case_317 | PASS | ok | ok | ok |
| case_318 | PASS | ok | ok | ok |
| case_319 | PASS | ok | ok | ok |
| case_320 | PASS | ok | ok | ok |
| case_322 | PASS | ok | ok | ok |
| case_323 | PASS | ok | ok | ok |
| case_325 | PASS | ok | ok | ok |
| case_326 | PASS | ok | ok | ok |
| case_327 | PASS | ok | ok | ok |
| case_328 | PASS | ok | ok | ok |
| case_329 | PASS | ok | ok | ok |
| case_330 | PASS | ok | ok | ok |
| case_331 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_332 | PASS | ok | ok | ok |
| case_333 | WARN | ok | WARN: LLM judge: The rationale states 'No completed tests exist, so no findings are reported,' but the structured fields contain a finding: 'Switch if the 'copy with location na | ok |
| case_334 | PASS | ok | ok | ok |
| case_335 | PASS | ok | ok | ok |
| case_336 | WARN | ok | WARN: LLM judge: The rationale claims the peer ad (ad_64) data 'fails the window check' and is 'not comparable', but the structured metrics list ad_64 with 'confirmed' status an | ok |
| case_337 | PASS | ok | ok | ok |
| case_339 | PASS | ok | ok | ok |
| case_340 | WARN | ok | WARN: LLM judge: The rationale states ad_113 (scope_854) has the 'lowest' CPO among funded candidates, but the metrics show ad_114 (scope_855) has a lower CPO of 4.91 compared t | ok |
| case_342 | PASS | ok | ok | ok |
| case_343 | PASS | ok | ok | ok |
| case_346 | PASS | ok | ok | ok |
| case_347 | PASS | ok | ok | ok |
| case_348 | PASS | ok | ok | ok |
| case_349 | PASS | ok | ok | ok |
| case_350 | PASS | ok | ok | ok |
| case_351 | PASS | ok | ok | ok |
| case_352 | PASS | ok | ok | ok |
| case_353 | PASS | ok | ok | ok |
| case_354 | PASS | ok | ok | ok |
| case_355 | PASS | ok | ok | ok |
| case_358 | PASS | ok | ok | ok |
| case_359 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_360 | PASS | ok | ok | ok |
| case_361 | PASS | ok | ok | ok |
| case_362 | PASS | ok | ok | ok |
| case_364 | WARN | ok | WARN: LLM judge: The rationale claims ad_123 delivers '266 outcomes' and a 'lower cost-per-outcome (4.32)', but the structured metrics only provide 'net_value_per_dollar' (8.73)<br>WARN: LLM judge: The rationale claims ad_124 has '210 outcomes' and a 'CPO' of '5.47', but the structured metrics only provide 'net_value_per_dollar' (6.68) and do not contain o | ok |
| case_365 | PASS | ok | ok | ok |
| case_366 | WARN | ok | WARN: LLM judge: The rationale states ad_29 has a 'confirmed primary outcome (60)', but the structured metrics show the primary metric 'cost_per_outcome' has a value of 10.26, n | ok |
| case_367 | PASS | ok | ok | ok |
| case_370 | PASS | ok | ok | ok |
| case_371 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_372 | PASS | ok | ok | ok |
| case_374 | PASS | ok | ok | ok |
| case_375 | PASS | ok | ok | ok |
| case_376 | PASS | ok | ok | ok |
| case_377 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_378 | PASS | ok | ok | ok |
| case_379 | PASS | ok | ok | ok |
| case_380 | WARN | ok | WARN: LLM judge: The rationale claims ad_21 is the 'lowest-cost eligible cut', but ad_23 has a lower cost_per_outcome ($6.41 vs $9.62). Although ad_23 is ineligible due to the s | ok |
| case_382 | PASS | ok | ok | ok |
| case_383 | PASS | ok | ok | ok |
| case_384 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_385 | WARN | ok | WARN: LLM judge: The rationale states 'no other eligible candidate can be funded within the remaining amount', but ad_97 is eligible (meets secondary limit 6.12% <= 10%) and has | ok |
| case_386 | PASS | ok | ok | ok |
| case_387 | PASS | ok | ok | ok |
| case_388 | PASS | ok | ok | ok |
| case_389 | PASS | ok | ok | ok |
| case_390 | PASS | ok | ok | ok |
| case_391 | PASS | ok | ok | ok |
| case_392 | PASS | ok | ok | ok |
| case_393 | PASS | ok | ok | ok |
| case_394 | PASS | ok | ok | ok |
| case_395 | PASS | ok | ok | ok |
| case_396 | PASS | ok | ok | ok |
| case_397 | PASS | ok | ok | ok |
| case_398 | WARN | ok | WARN: LLM judge: The rationale states that Ad_136 is not funded because its secondary rate of 10.34% exceeds the 12% limit, but the structured metrics show that 10.34% is within | ok |
| case_399 | WARN | ok | WARN: LLM judge: The narrative claims ad_123 achieves a net value of $5.74, but the structured metrics show a value of 6.31.<br>WARN: LLM judge: The narrative claims ad_182 has a net value of $3.39, but the structured metrics show the value is null (unavailable). | ok |
| case_400 | WARN | ok | WARN: LLM judge: The rationale states that the primary outcome for ad_47 is pending confirmation, but the structured metrics show its status as 'confirmed' with a value of 8.78. | ok |
| case_401 | PASS | ok | ok | ok |
| case_402 | PASS | ok | ok | ok |
| case_404 | PASS | ok | ok | ok |
| case_406 | WARN | ok | WARN: LLM judge: The findings mention 'failed_guide_delivery_rate' staying <= 10%, but the structured secondary metric is 'post_publish_verification_failure_rate'. | ok |
| case_407 | PASS | ok | ok | ok |
| case_408 | PASS | ok | ok | ok |
| case_409 | PASS | ok | ok | ok |
| case_411 | PASS | ok | ok | ok |
| case_412 | PASS | ok | ok | ok |
| case_413 | PASS | ok | ok | ok |
| case_414 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_93 in New York (scope_322)', but the structured fields do not provide geographic labels for scopes; 'New York' is an unsupported claim.<br>WARN: LLM judge: The rationale states 'Ad_92 in California (scope_321)', but the structured fields do not provide geographic labels for scopes; 'California' is an unsupported cl | ok |
| case_415 | PASS | ok | ok | ok |
| case_416 | WARN | ok | WARN: LLM judge: The rationale claims 'Pending evidence on the test‑mode checkout question could justify reallocating the remaining $15', but the structured fields contain no me | ok |
| case_417 | PASS | ok | ok | ok |
| case_418 | PASS | ok | ok | ok |
| case_419 | PASS | ok | ok | ok |
| case_421 | PASS | ok | ok | ok |
| case_422 | PASS | ok | ok | ok |
| case_423 | PASS | ok | ok | ok |
| case_424 | PASS | ok | ok | ok |
| case_425 | PASS | ok | ok | ok |
| case_426 | PASS | ok | ok | ok |
| case_427 | PASS | ok | ok | ok |
| case_429 | PASS | ok | ok | ok |
| case_430 | PASS | ok | ok | ok |
| case_431 | PASS | ok | ok | ok |
| case_432 | PASS | ok | ok | ok |
| case_433 | PASS | ok | ok | ok |
| case_434 | PASS | ok | ok | ok |
| case_435 | PASS | ok | ok | ok |
| case_436 | PASS | ok | ok | ok |
| case_437 | PASS | ok | ok | ok |
| case_438 | PASS | ok | ok | ok |
| case_440 | PASS | ok | ok | ok |
| case_441 | PASS | ok | ok | ok |
| case_442 | PASS | ok | ok | ok |
| case_443 | PASS | ok | ok | ok |
| case_444 | PASS | ok | ok | ok |
| case_446 | PASS | ok | ok | ok |
| case_447 | PASS | ok | ok | ok |
| case_448 | PASS | ok | ok | ok |
| case_449 | PASS | ok | ok | ok |
| case_450 | PASS | ok | ok | ok |
| case_451 | PASS | ok | ok | ok |
| case_452 | PASS | ok | ok | ok |
| case_453 | PASS | ok | ok | ok |
| case_454 | PASS | ok | ok | ok |
| case_455 | PASS | ok | ok | ok |
| case_456 | WARN | ok | WARN: LLM judge: The rationale mentions a 'best_video_segment window 00:03–00:05', but the structured fields do not contain any video segment data or timestamps, making this cla | ok |
| case_457 | PASS | ok | ok | ok |
| case_458 | PASS | ok | ok | ok |
| case_459 | PASS | ok | ok | ok |
| case_460 | PASS | ok | ok | ok |
| case_461 | PASS | ok | ok | ok |
| case_462 | PASS | ok | ok | ok |
| case_463 | PASS | ok | ok | ok |
| case_464 | PASS | ok | ok | ok |
| case_465 | PASS | ok | ok | ok |
| case_466 | PASS | ok | ok | ok |
| case_467 | PASS | ok | ok | ok |
| case_468 | PASS | ok | ok | ok |
| case_469 | PASS | ok | ok | ok |
| case_470 | PASS | ok | ok | ok |
| case_471 | WARN | ok | WARN: LLM judge: The rationale claims 'additional evidence on long-term retention could alter the recommendation,' but the structured fields show no pending or excluded evidence | ok |
| case_472 | PASS | ok | ok | ok |
| case_473 | WARN | ok | WARN: LLM judge: The rationale states ad_38 'performed better, lowering the cost per outcome to $14.10' compared to ad_37 at $8.06, but a higher cost per outcome ($14.10 > $8.06 | ok |
| case_474 | WARN | ok | WARN: LLM judge: Narrative references cost per outcome values (3.65 and 6.18) which are not present in the structured metrics; the objective is net_value, not cost per outcome.  | ok |
| case_477 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_12... is not funded', but the structured allocations show ad_12 received $73.<br>WARN: LLM judge: The rationale states ad_12 'does not meet the criteria', but the structured fields show its secondary metric (7.14%) meets the limit (<= 10%) and it has confirm | ok |
| case_479 | PASS | ok | ok | ok |
| case_480 | PASS | ok | ok | ok |
| case_481 | WARN | ok | WARN: LLM judge: Narrative claims no misrouting occurred, yet the metric for ad_107 shows a live_mode_misrouting_rate of 2.0%, which is at the limit but not zero. This contradic | ok |
| case_482 | PASS | ok | ok | ok |
| case_483 | PASS | ok | ok | ok |
| case_484 | PASS | ok | ok | ok |
| case_485 | WARN | ok | WARN: LLM judge: The rationale claims ad_47 'did not meet the secondary limit', but the structured metrics show ad_47's failed_guide_delivery_rate is 6.12%, which is below the 8 | ok |
| case_486 | PASS | ok | ok | ok |
| case_487 | PASS | ok | ok | ok |
| case_488 | PASS | ok | ok | ok |
| case_490 | WARN | ok | WARN: LLM judge: The rationale states that ad_76 is funded in 'Greater London and West Midlands', but the structured fields show ad_76 is allocated only to scope_318 (West Midla<br>WARN: LLM judge: The rationale claims 'The comparison requires at least $28 of media per arm, which is met.' However, the allocation for ad_76 is $78 and ad_75 is $85. While bot | ok |
| case_491 | PASS | ok | ok | ok |
| case_492 | WARN | ok | WARN: LLM judge: The rationale mentions 'The spend from ad_123, which is $943.32', but the structured fields do not contain any spend data for ad_123, only metrics. This amount  | ok |
| case_494 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_495 | WARN | ok | WARN: LLM judge: The rationale states the allocations 'have already met the cost per outcome limits of 6.5 and 9.1'. The structured fields show these are the *values* of the cos | ok |
| case_497 | PASS | ok | ok | ok |
| case_498 | PASS | ok | ok | ok |
| case_499 | WARN | ok | WARN: LLM judge: Narrative states ad_42 is not funded because it does not meet the criteria, but the structured data shows ad_42’s secondary metric (eligible_fold8_return_rate)  | ok |
| case_500 | WARN | ok | WARN: LLM judge: The rationale mentions a 'shared cap of $138' and a date '2026-11-10', which are not present in the structured fields (budget is $130, no cap or date fields pro<br>WARN: LLM judge: The rationale states a test is 'pending approval', which is not reflected in the structured fields (no status field for tests/approvals). | ok |
| case_501 | PASS | ok | ok | ok |
| case_502 | WARN | ok | WARN: LLM judge: The rationale mentions 'failing checks on goal, audience, and window' for a past campaign report, which is not supported by the structured fields (no such check<br>WARN: LLM judge: The rationale claims the creative for ad_01 'effectively communicates the offer', which is a qualitative claim not supported by the structured metrics. | ok |
| case_503 | PASS | ok | ok | ok |
| case_505 | WARN | ok | WARN: LLM judge: The rationale compares Ad_117's CPO (3.62) to Ad_118's CPO (5.44), but Ad_118 has two scopes in the metrics: scope_975 (CPO 5.44) and scope_976 (CPO 7.7). The a | ok |
| case_507 | PASS | ok | ok | ok |
| case_510 | WARN | ok | WARN: LLM judge: The rationale states Ad_132 has a 'lower cost per outcome (CPO) of $6.05 compared to $4.54 for ad_131'. This is factually incorrect; $6.05 is higher than $4.54. | ok |
| case_512 | WARN | ok | WARN: LLM judge: Narrative references cost per outcome (CPO) as a reason for funding ad_11 in scope_980, yet the objective for this case is max_confirmed_outcomes, not CPO. This | ok |
| case_513 | WARN | ok | WARN: LLM judge: The rationale discusses specific image files ('media/chagee/tiramisu-teas-1-1714832280077078-02.jpg' and '...-01.jpg') and their approval status, which are not <br>WARN: LLM judge: The rationale mentions a 'latest closed cancellation cohort' with a rate of 8.91%, which matches ad_101's metric, but the structured fields show ad_101's second | ok |
| case_514 | WARN | ok | WARN: LLM judge: Narrative claims remaining $63 can be used for ad_92, but ad_92 is not allocated in the allocations list. | ok |
| case_515 | PASS | ok | ok | ok |
| case_516 | WARN | ok | WARN: LLM judge: Narrative states ad_09 is excluded due to creative clearance not being satisfied, yet metrics show ad_09 has confirmed outcomes and meets the secondary limit. | ok |
| case_517 | WARN | ok | WARN: LLM judge: The rationale states 'The peer ad (ad_33) is not comparable due to differing delivery windows', but ad_33 is the funded ad in the current plan, not a peer or re | ok |
| case_518 | WARN | ok | WARN: LLM judge: Narrative claims that ad_128 is unallocated, but the structured data shows no unallocated amount (unallocated is 0) and only ad_127 is allocated. The narrative  | ok |
| case_519 | WARN | ok | WARN: LLM judge: The rationale states ad_25 'remains unallocated as it does not meet the budget criteria', but the structured fields show ad_25 has a cost_per_outcome of $3.49 a | ok |
| case_520 | WARN | ok | WARN: LLM judge: Narrative states ad_13 will be committed, but the allocations list is empty. Additionally, the narrative claims ad_12 cannot be valued due to lack of signed val | ok |
| case_521 | PASS | ok | ok | ok |
| case_522 | PASS | ok | ok | ok |
| case_523 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_85 has a lower cost per outcome ($2.19) and a lower first-order delivery failure rate (7.97%) compared to ad_86 ($2.82) and (7.79%)'. T | ok |
| case_525 | PASS | ok | ok | ok |
| case_526 | PASS | ok | ok | ok |
| case_528 | PASS | ok | ok | ok |
| case_529 | WARN | ok | WARN: LLM judge: The rationale states that ad_93 is funded because it has a 'lower cost per outcome' compared to other ads, but the metrics show ad_92 in scope_994 has a lower C | ok |
| case_531 | PASS | ok | ok | ok |
| case_532 | WARN | ok | WARN: LLM judge: The rationale claims Ad_11 has a higher contribution per qualifying unit ($25) compared to ad_09 ($18), but the structured metrics show net_value_per_dollar of  | ok |
| case_533 | PASS | ok | ok | ok |
| case_534 | WARN | ok | WARN: LLM judge: The rationale states 'The first sandbox publish failure rate is not a concern as it is unallocated' and 'The secondary limit... is not applicable here', which c | ok |
| case_535 | PASS | ok | ok | ok |
| case_536 | WARN | ok | WARN: LLM judge: Narrative incorrectly states that the current account clearance video had more viewers than the product demo first video, contradicting the metric data. | ok |
| case_537 | PASS | ok | ok | ok |
| case_538 | PASS | ok | ok | ok |
| case_539 | PASS | ok | ok | ok |
| case_541 | PASS | ok | ok | ok |
| case_542 | PASS | ok | ok | ok |
| case_543 | PASS | ok | ok | ok |
| case_544 | PASS | ok | ok | ok |
| case_545 | PASS | ok | ok | ok |
| case_546 | PASS | ok | ok | ok |
| case_547 | WARN | ok | WARN: LLM judge: The rationale claims the funded ad (ad_124) achieved a 'lower cost per outcome (3.24)', but the structured fields show the objective is 'net_value' and the prim<br>WARN: LLM judge: The rationale suggests the next spend should focus on ad_123 because it has 'higher potential for net value', but the structured data shows ad_123 has a net_val | ok |
| case_548 | PASS | ok | ok | ok |
| case_550 | WARN | ok | WARN: LLM judge: The rationale states 'The remaining budget is unallocated', but the structured fields show 'unallocated' is '0' and the full budget of $125 is allocated to ad_1 | ok |
| case_551 | WARN | ok | WARN: LLM judge: Narrative claims ad_136 has a lower cost per outcome ($6.03) than ad_135 ($4.66), which is incorrect; ad_136 actually has a higher CPO. | ok |
| case_552 | WARN | ok | WARN: LLM judge: The rationale claims ad_64 has a lower cost per outcome (8.88) compared to ad_63 (5.33), which is factually incorrect; 8.88 is higher than 5.33.<br>WARN: LLM judge: The rationale states 'There is $35 unallocated in scope_1013', but the structured fields show a global unallocated amount of $35, not specific to a scope, and t | ok |
| case_553 | PASS | ok | ok | ok |
| case_554 | PASS | ok | ok | ok |
| case_555 | PASS | ok | ok | ok |
| case_556 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_29... is funded in scope_1016' with a CPO of $5.77, but the metrics for ad_29 in scope_1016 show a CPO of $7.55. The CPO of $5.77 corre | ok |
| case_557 | PASS | ok | ok | ok |
| case_559 | WARN | ok | WARN: LLM judge: The rationale claims ad_51 has '13 confirmed outcomes on $115.06 spend', but the structured fields show an allocation of only $62 and do not provide any data re<br>WARN: LLM judge: The rationale states ad_51 'meets the 11-outcome minimum', but the structured fields do not contain any information about outcome counts or minimum thresholds. | ok |
| case_561 | PASS | ok | ok | ok |
| case_562 | PASS | ok | ok | ok |
| case_565 | PASS | ok | ok | ok |
| case_567 | PASS | ok | ok | ok |
| case_568 | PASS | ok | ok | ok |
| case_569 | PASS | ok | ok | ok |
| case_570 | PASS | ok | ok | ok |
| case_571 | PASS | ok | ok | ok |
| case_572 | PASS | ok | ok | ok |
| case_573 | WARN | ok | WARN: LLM judge: The rationale states 'the peer ad is not comparable due to differing goals and windows', but the structured fields show both ad_113 and ad_114 have the same sco | ok |
| case_574 | PASS | ok | ok | ok |
| case_575 | WARN | ok | WARN: LLM judge: The rationale states Ad_34 has a 'higher secondary metric (eligible_case_return_rate) of 8.51% compared to ad_33', but the metrics show ad_33 has a rate of 7.55 | ok |
| case_576 | PASS | ok | ok | ok |
| case_577 | PASS | ok | ok | ok |
| case_578 | PASS | ok | ok | ok |
| case_579 | WARN | ok | WARN: LLM judge: Narrative claims ad_210’s secondary metric (5.88%) was slightly above the limit, but the limit is 8% and 5.88% is below it.<br>WARN: LLM judge: Narrative states ad_210 meets the secondary limit better than ad_211, yet ad_211’s secondary metric (5.56%) is lower than ad_210’s (5.88%), so ad_211 actually m | ok |
| case_580 | PASS | ok | ok | ok |
| case_581 | PASS | ok | ok | ok |
| case_582 | PASS | ok | ok | ok |
| case_584 | PASS | ok | ok | ok |
| case_585 | WARN | ok | WARN: LLM judge: Narrative states that ad_118 in scope_1036 did not meet the secondary limit of 10%, but the structured metrics show a secondary value of 7.28% which meets the l | ok |
| case_586 | WARN | ok | WARN: LLM judge: Narrative claims Ad_76 has a cost per outcome of $3.79, but with an allocation of $73 and 120 outcomes the actual CPO is $0.61. The stated CPO is incorrect.<br>WARN: LLM judge: Narrative claims Ad_75 has a cost per outcome of $4.74, but with an allocation of $82 and 96 outcomes the actual CPO is $0.85. The stated CPO is incorrect.<br>WARN: LLM judge: Narrative states Ad_75 exceeds the secondary limit of 18% with a 15.66% no‑show rate, but 15.66% is below the 18% limit and therefore meets the limit. This clai | ok |
| case_587 | WARN | ok | WARN: LLM judge: Narrative claims that ad_61 did not meet the secondary limit of 9.8%, yet the structured metrics indicate a secondary value of 9.8% which satisfies the <=12% li | ok |
| case_588 | WARN | ok | WARN: LLM judge: Narrative states that ad_218 did not meet the secondary limit, but structured data shows ad_218's eligible_air_monarch_iv_return_rate is 7.14% which meets the <<br>WARN: LLM judge: Narrative claims that creative clearance for both ads is not satisfied, yet no creative clearance information is present in the structured fields, making this c<br>WARN: LLM judge: Narrative references a potential switch if arm_02 lowers cost per outcome and secondary rate stays within 12%, but arm_02 and a 12% secondary limit are not defi | ok |
| case_589 | WARN | ok | WARN: LLM judge: Narrative asserts that ad_51 did not meet the secondary limit of 8%, but the structured metrics show a secondary value of 5.56% which is within the limit. | ok |
| case_590 | PASS | ok | ok | ok |
| case_591 | PASS | ok | ok | ok |
| case_592 | WARN | ok | WARN: LLM judge: Narrative states ad_76 is in West Midlands, but metrics show ad_76 has two scopes (scope_315 and scope_316) with one not identified as West Midlands; this scope<br>WARN: LLM judge: Narrative claims the unallocated $57 will be used for a separate test slot in Greater London, yet no such allocation or scope is present in the structured field | ok |
| case_593 | PASS | ok | ok | ok |
| case_595 | PASS | ok | ok | ok |
| case_596 | WARN | ok | WARN: LLM judge: Narrative claims that Ad_156 does not meet the eligible_fold8_return_rate limit, but structured data shows its eligible_fold8_return_rate is 8.0% which meets th | ok |
| case_597 | PASS | ok | ok | ok |
| case_598 | PASS | ok | ok | ok |
| case_599 | PASS | ok | ok | ok |
| case_600 | PASS | ok | ok | ok |
| case_601 | WARN | ok | WARN: question mentions a test/comparison but none reported<br>WARN: LLM judge: Narrative mentions an unallocated budget of $732.72 and references a delivery_2348 spend, neither of which appear in the structured fields. | ok |
| case_602 | PASS | ok | ok | ok |
| case_603 | PASS | ok | ok | ok |
| case_604 | PASS | ok | ok | ok |
| case_605 | WARN | ok | WARN: LLM judge: The rationale states 'Pending data on the secondary metric could change the recommendation,' but the structured fields show the secondary metric (stock_related_<br>WARN: LLM judge: The rationale claims Ad_68 has a 'lower cost per outcome' compared to Ad_67, which is true for scope_1053 (4.73 vs 7.57), but the narrative implies a general su | ok |
| case_606 | PASS | ok | ok | ok |
| case_607 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_38... did not meet the secondary limit of 5.88%.' This is incorrect. The structured fields show Ad_38's secondary metric value is 5.88% | ok |
| case_608 | PASS | ok | ok | ok |
| case_609 | PASS | ok | ok | ok |
| case_610 | PASS | ok | ok | ok |
| case_611 | WARN | ok | WARN: LLM judge: The rationale states 'The ad with the lowest cost per outcome, ad_135, was funded with the entire budget.' However, the structured metrics show that ad_136 in s | ok |
| case_612 | PASS | ok | ok | ok |
| case_613 | WARN | ok | WARN: LLM judge: The rationale states 'The secondary metric, post-publish verification failure rate, also improved from 8.8% to 9.38%.' This is a contradiction. An increase from | ok |
| case_614 | PASS | ok | ok | ok |
| case_617 | PASS | ok | ok | ok |
| case_618 | WARN | ok | WARN: LLM judge: Narrative claims ad_45 should be funded, but allocations do not include ad_45 and unallocated budget is 0. | ok |
| case_619 | WARN | ok | WARN: LLM judge: The narrative claims ad_82 has '12 confirmed outcomes', but this specific count is not present in the structured fields (only cost_per_outcome and substitution_ | ok |
| case_620 | WARN | ok | WARN: LLM judge: Narrative states ad_64 in scope_1069 has a lower cost per outcome (15.51) than in scope_1068 (5.84), which is incorrect; 15.51 is higher. Narrative also says th | ok |
| case_621 | PASS | ok | ok | ok |
| case_622 | PASS | ok | ok | ok |
| case_624 | PASS | ok | ok | ok |
| case_625 | WARN | ok | WARN: LLM judge: Narrative states ad_76 has a lower cost per outcome (6.27) than ad_75 (6.27), but the values are equal. Narrative also claims the budget is fully allocated, yet | ok |
| case_626 | PASS | ok | ok | ok |
| case_627 | PASS | ok | ok | ok |
| case_628 | WARN | ok | WARN: LLM judge: The rationale claims 'Ad_82 has a lower cost per outcome (CPO)', but the structured data shows ad_82 has a CPO of $5.62, which is higher than ad_81's CPO of $3. | ok |
| case_629 | PASS | ok | ok | ok |
| case_631 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_97 has a lower cost per outcome (CPO) of $3.83 compared to $5.36 for ad_98', but the structured data shows ad_97 has a CPO of $5.36 and<br>WARN: LLM judge: The rationale states 'its secondary metric of 15.00% is above the limit of 10%' referring to Ad_97, but the structured data shows ad_97's seven_day_uninstall_ra | ok |
| case_632 | PASS | ok | ok | ok |
| case_634 | PASS | ok | ok | ok |
| case_635 | PASS | ok | ok | ok |
| case_638 | PASS | ok | ok | ok |
| case_639 | PASS | ok | ok | ok |
| case_640 | PASS | ok | ok | ok |
| case_641 | PASS | ok | ok | ok |
| case_642 | PASS | ok | ok | ok |
| case_643 | PASS | ok | ok | ok |
