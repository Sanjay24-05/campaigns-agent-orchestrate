# Evaluation report

Output: `output.csv` · cases: 500 · PASS 400 · WARN 100 · FAIL 0

Checks are an independent re-implementation from the raw sqlite files (no agent code imported).
- **Evidence**: cited IDs exist, scopes belong to the case, no post-cutoff report cited as used, trace shows a retrieval step covering cited records, brief cited.
- **Reasoning**: CPO and secondary rates recomputed from raw reports match, meets_limit consistent, analyzed comparisons match ab_tests arms, proposed-test cost = 2 arms + fees and available = budget − rollout.
- **Decision**: funded scopes eligible and in-case, secondary settled and within limit (recomputed), scope caps and ad limits respected, budget reconciles.

LLM judge (WARN-only): 388 of 500 cases judged (groq/openai/gpt-oss-120b, groq/openai/gpt-oss-20b, groq/qwen/qwen3.8-27b, ollama/qwen2.5:7b); flagged claims appear as Reasoning WARN.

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
| case_44 | PASS | ok | ok | ok |
| case_46 | PASS | ok | ok | ok |
| case_47 | PASS | ok | ok | ok |
| case_48 | WARN | ok | WARN: LLM judge: The rationale claims the secondary metric qualified_demo_no_show_rate improved from 18.75% to 19.2%, but 19.2% is higher (worse) than 18.75%<br>WARN: LLM judge: The rationale attributes the cost per outcome improvement to the copy edit, yet provides no evidence for the claimed increase in attended qualified demos (44 to | ok |
| case_49 | PASS | ok | ok | ok |
| case_50 | WARN | ok | WARN: LLM judge: The rationale says $119 is unallocated because ad_05 fails the secondary limit in scope_288, but the metric shows ad_05 in scope_288 meets the limit (8.89% ≤ 12<br>WARN: LLM judge: The rationale notes ad_05 in scope_287 met the limit but was only partially funded, yet the allocations list no funding for ad_05 at all | ok |
| case_52 | PASS | ok | ok | ok |
| case_54 | WARN | ok | WARN: LLM judge: The rationale states that $89 is unallocated because ad_41 did not meet the secondary limit, but the metrics show ad_41 meets the limit and the allocations list | ok |
| case_55 | PASS | ok | ok | ok |
| case_57 | PASS | ok | ok | ok |
| case_58 | PASS | ok | ok | ok |
| case_59 | PASS | ok | ok | ok |
| case_60 | WARN | ok | WARN: LLM judge: The secondary limit of invalid_campaign_code_rate is not met by ad_71 at 8.0%, while ad_72 fails the limit at 11.0%. | ok |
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
| case_73 | WARN | ok | WARN: LLM judge: Narrative references ad_136 and its cost per outcome, yet ad_136 is not allocated in the budget. The structured fields show ad_136 metrics but no allocation, co | ok |
| case_74 | PASS | ok | ok | ok |
| case_75 | PASS | ok | ok | ok |
| case_76 | PASS | ok | ok | ok |
| case_77 | WARN | ok | WARN: LLM judge: Narrative discusses ad_46 and its cost per outcome, but ad_46 is not allocated in the budget. The structured fields include ad_46 metrics while the allocation o | ok |
| case_78 | PASS | ok | ok | ok |
| case_80 | WARN | ok | WARN: LLM judge: Narrative references ad_107 and its cost per outcome, yet ad_107 is not allocated in the budget. The structured fields include ad_107 metrics while the allocati | ok |
| case_81 | PASS | ok | ok | ok |
| case_82 | PASS | ok | ok | ok |
| case_83 | PASS | ok | ok | ok |
| case_85 | WARN | ok | WARN: LLM judge: Narrative discusses ad_174 and its cost per outcome, but ad_174 is not allocated in the budget. The structured fields include ad_174 metrics while the allocatio | ok |
| case_86 | PASS | ok | ok | ok |
| case_87 | PASS | ok | ok | ok |
| case_88 | PASS | ok | ok | ok |
| case_89 | WARN | ok | WARN: LLM judge: Narrative discusses ad_153 and its cost per outcome, but ad_153 is not allocated in the budget. The structured fields include ad_153 metrics while the allocatio | ok |
| case_90 | WARN | ok | WARN: LLM judge: Ad_05 is not fully funded as its secondary metric (kit_eligibility_rejection_rate) exceeds the limit of 12%, but the narrative states that the remaining $17 is  | ok |
| case_91 | PASS | ok | ok | ok |
| case_93 | PASS | ok | ok | ok |
| case_94 | PASS | ok | ok | ok |
| case_99 | PASS | ok | ok | ok |
| case_100 | PASS | ok | ok | ok |
| case_101 | PASS | ok | ok | ok |
| case_102 | PASS | ok | ok | ok |
| case_103 | WARN | ok | ok | WARN: ad_55/scope_1115 $130.0 above the latest ad limit row (check signed vs superseded) |
| case_106 | WARN | ok | WARN: question mentions a test/comparison but none reported<br>WARN: LLM judge: Narrative discusses ad_118 and its cost per outcome, but ad_118 is not allocated in the budget. The structured fields include ad_118 metrics while the allocatio | ok |
| case_107 | PASS | ok | ok | ok |
| case_109 | WARN | ok | WARN: LLM judge: Narrative discusses ad_58 and its cost per outcome, but ad_58 is not allocated in the budget. The structured fields include ad_58 metrics while the allocation o | ok |
| case_111 | PASS | ok | ok | ok |
| case_112 | WARN | ok | WARN: LLM judge: Narrative discusses ad_85 and its cost per outcome, but ad_85 is not allocated in the budget. The structured fields include ad_85 metrics while the allocation o | ok |
| case_113 | PASS | ok | ok | ok |
| case_114 | PASS | ok | ok | ok |
| case_115 | PASS | ok | ok | ok |
| case_116 | WARN | ok | WARN: LLM judge: Narrative discusses ad_71 and its cost per outcome, but ad_71 is not allocated in the budget. The structured fields include ad_71 metrics while the allocation o | ok |
| case_117 | PASS | ok | ok | ok |
| case_118 | PASS | ok | ok | ok |
| case_119 | PASS | ok | ok | ok |
| case_121 | PASS | ok | ok | ok |
| case_122 | WARN | ok | WARN: LLM judge: Ad_101 is funded in scope_326 with $71 of the $176 budget, leaving $37 unallocated, but the narrative states that the test in scope_325 with ad_102 has a higher | ok |
| case_123 | PASS | ok | ok | ok |
| case_124 | PASS | ok | ok | ok |
| case_126 | PASS | ok | ok | ok |
| case_127 | PASS | ok | ok | ok |
| case_128 | PASS | ok | ok | ok |
| case_129 | PASS | ok | ok | ok |
| case_131 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_132 | WARN | ok | WARN: LLM judge: Ad ad_11 is not funded due to its unverified creative clearance status, which is a requirement for placement approval, but the narrative states that ad ad_11 is | ok |
| case_133 | PASS | ok | ok | ok |
| case_134 | PASS | ok | ok | ok |
| case_135 | PASS | ok | ok | ok |
| case_138 | WARN | ok | WARN: LLM judge: Ad ad_23, with a CPO of $6.22 and a secondary metric of 6.25%, is fully funded at $77, but the narrative states that the remaining $46 is unallocated and will b | ok |
| case_139 | PASS | ok | ok | ok |
| case_140 | PASS | ok | ok | ok |
| case_141 | PASS | ok | ok | ok |
| case_142 | PASS | ok | ok | ok |
| case_143 | WARN | ok | WARN: LLM judge: Narrative states ad_114 has a lower cost per outcome (CPO) of $9.40 compared to ad_113’s $6.08, yet the structured metrics show ad_113’s CPO is $6.08 and ad_114 | ok |
| case_145 | PASS | ok | ok | ok |
| case_147 | WARN | ok | WARN: LLM judge: Narrative claims ad_55 has a lower cost per outcome (5.49 USD) than ad_54 (4.05 USD), but 5.49 is higher than 4.05.<br>WARN: LLM judge: Narrative states ad_54’s secondary limit of 21.00% is exceeded, yet the metric shows it does not meet the limit (meets_limit:false). | ok |
| case_148 | PASS | ok | ok | ok |
| case_149 | WARN | ok | WARN: LLM judge: Narrative asserts the secondary limit is not applicable because both ads have no unverified outcomes, but the metrics provide secondary values (7.28% and 8.14%) | ok |
| case_150 | PASS | ok | ok | ok |
| case_151 | WARN | ok | WARN: LLM judge: Narrative refers to a cost per outcome (CPO) of $7.03 for ad_124, but the objective is net_value and the metric provided is net_value_per_dollar. The narrative  | ok |
| case_152 | PASS | ok | ok | ok |
| case_153 | PASS | ok | ok | ok |
| case_155 | PASS | ok | ok | ok |
| case_156 | PASS | ok | ok | ok |
| case_157 | PASS | ok | ok | ok |
| case_158 | WARN | ok | WARN: LLM judge: Narrative claims ad_123 has a signed contribution per qualifying unit of $22 versus ad_124’s $25, yet the metrics show net_value_per_dollar of 3.85 for ad_123 a<br>WARN: LLM judge: Narrative states ad_124 is not funded because it fails the secondary limit, but the metric shows its coastal_collection_return_rate of 4.17% meets the <=8% limi | ok |
| case_160 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_161 | PASS | ok | ok | ok |
| case_162 | PASS | ok | ok | ok |
| case_164 | WARN | ok | WARN: LLM judge: Narrative states ad_05 exceeded the secondary limit with a 9.62% rejection rate, but the metric indicates it meets the <=12% limit (meets_limit:true). | ok |
| case_165 | PASS | ok | ok | ok |
| case_166 | WARN | ok | WARN: LLM judge: Narrative claims the peer ad (ad_113) did not meet benchmark criteria for comparison due to failing the goal check, but the metrics show ad_113 meets the second | ok |
| case_168 | PASS | ok | ok | ok |
| case_169 | PASS | ok | ok | ok |
| case_170 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_171 | PASS | ok | ok | ok |
| case_172 | PASS | ok | ok | ok |
| case_173 | PASS | ok | ok | ok |
| case_175 | PASS | ok | ok | ok |
| case_176 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_177 | PASS | ok | ok | ok |
| case_178 | PASS | ok | ok | ok |
| case_179 | PASS | ok | ok | ok |
| case_180 | WARN | ok | WARN: LLM judge: Narrative claims ad_51 does not meet the CPO limit, yet no CPO metric is provided and ad_51 is not funded; the claim is unsupported by the structured data. | ok |
| case_182 | PASS | ok | ok | ok |
| case_183 | PASS | ok | ok | ok |
| case_184 | PASS | ok | ok | ok |
| case_188 | WARN | ok | WARN: LLM judge: Narrative states ad_34 was excluded due to creative clearance issues, but the structured metrics include ad_34, implying it was considered; this contradicts the | ok |
| case_189 | PASS | ok | ok | ok |
| case_190 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_191 | PASS | ok | ok | ok |
| case_192 | WARN | ok | WARN: LLM judge: Narrative says ad_201 is the only unallocated budget, but the structured data shows the entire $150 budget is unallocated and ad_201 is not funded; the claim is | ok |
| case_193 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_195 | WARN | ok | WARN: LLM judge: Narrative claims ad_128 has a lower cost per outcome than ad_127, but the metrics show ad_128’s CPO ($7.66) is higher than ad_127’s ($4.98); the statement is co | ok |
| case_196 | PASS | ok | ok | ok |
| case_197 | WARN | ok | WARN: LLM judge: Narrative states ad_75 is left unallocated, yet the structured allocations include ad_75 with $69; the claim conflicts with the data. | ok |
| case_198 | PASS | ok | ok | ok |
| case_199 | WARN | ok | WARN: LLM judge: Narrative references cost per outcome (CPO) values for ad_51 and ad_50, but the structured metrics provide net_value_per_dollar instead; the narrative’s CPO com | ok |
| case_200 | PASS | ok | ok | ok |
| case_201 | WARN | ok | WARN: LLM judge: Narrative says ad_42 with a lower return rate of 6.25% is not funded, but the structured allocations include ad_42 with $35; the claim contradicts the allocatio | ok |
| case_202 | PASS | ok | ok | ok |
| case_205 | PASS | ok | ok | ok |
| case_207 | PASS | ok | ok | ok |
| case_208 | PASS | ok | ok | ok |
| case_209 | WARN | ok | WARN: LLM judge: The ad 'ad_54' is not funded due to a higher CPO of $2.84 and a secondary metric of 77.5%, which fails the limit. However, the structured fields show that 'ad_5 | ok |
| case_210 | PASS | ok | ok | ok |
| case_211 | PASS | ok | ok | ok |
| case_212 | WARN | ok | WARN: LLM judge: Rationale cites ad_123 net_value of 176 and CPO of 7.01, but metrics show net_value_per_dollar 4.99 and no CPO value; the numbers do not match the structured da<br>WARN: LLM judge: Rationale states ad_124 has net_value 110 and CPO 11.22, yet metrics list ad_124 with net_value_per_dollar 2.74 and 1.47 for different scopes; the figures are i<br>WARN: LLM judge: Rationale claims the remaining budget is $130, whereas the structured data shows a remaining unallocated amount of $43 (budget 155 minus allocations 112). | ok |
| case_213 | PASS | ok | ok | ok |
| case_214 | PASS | ok | ok | ok |
| case_215 | PASS | ok | ok | ok |
| case_216 | WARN | ok | WARN: LLM judge: Rationale claims ad_194 did not meet the secondary metric limit, but metrics show its eligible_fold8_return_rate of 7.46% is below the 10% limit and meets the r<br>WARN: LLM judge: Rationale states ad_194 did not meet the cost per outcome limit, yet no such limit is defined for the objective; the metric value 11.24 USD is not compared to a | ok |
| case_217 | PASS | ok | ok | ok |
| case_218 | PASS | ok | ok | ok |
| case_219 | PASS | ok | ok | ok |
| case_221 | WARN | ok | WARN: LLM judge: Rationale says the remaining $130 will be allocated to ad_139, but the structured data shows only $15 unallocated (budget 130 minus allocations 115).<br>WARN: LLM judge: Rationale references a shared cap of $115 effective 2026-11-10, yet the budget and allocations do not reflect any such cap; the claim is unsupported by the stru | ok |
| case_222 | WARN | ok | WARN: LLM judge: The ad_159 arm has a higher number of qualifying outcomes (138) and a lower cost per outcome (CPO) of $5.38 compared to the control arm ad_50 with 84 qualifying | ok |
| case_224 | PASS | ok | ok | ok |
| case_225 | PASS | ok | ok | ok |
| case_226 | PASS | ok | ok | ok |
| case_227 | PASS | ok | ok | ok |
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
| case_267 | WARN | ok | WARN: LLM judge: Ad_47's secondary metric, failed_guide_delivery_rate, is 6.12%, which does not meet the limit of 8%. | ok |
| case_268 | PASS | ok | ok | ok |
| case_270 | PASS | ok | ok | ok |
| case_272 | PASS | ok | ok | ok |
| case_273 | PASS | ok | ok | ok |
| case_274 | PASS | ok | ok | ok |
| case_275 | WARN | ok | WARN: LLM judge: Ad_75's secondary metric, dealer_no_show_rate, is 33.33%, which does not meet the limit of 18%. | ok |
| case_276 | PASS | ok | ok | ok |
| case_277 | PASS | ok | ok | ok |
| case_281 | PASS | ok | ok | ok |
| case_282 | PASS | ok | ok | ok |
| case_283 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_285 | PASS | ok | ok | ok |
| case_287 | PASS | ok | ok | ok |
| case_288 | PASS | ok | ok | ok |
| case_289 | PASS | ok | ok | ok |
| case_290 | PASS | ok | ok | ok |
| case_291 | PASS | ok | ok | ok |
| case_293 | WARN | ok | WARN: LLM judge: Ad_12's seven_day_uninstall_rate is 12.07%, which does not meet the limit of 10%. | ok |
| case_294 | PASS | ok | ok | ok |
| case_295 | PASS | ok | ok | ok |
| case_296 | WARN | ok | WARN: LLM judge: Narrative states the secondary limit of coastal_collection_return_rate <= 8% is not currently met, yet the metrics show both ad_123 (5.13%) and ad_124 (4.17%) a | ok |
| case_297 | PASS | ok | ok | ok |
| case_298 | WARN | ok | WARN: LLM judge: Narrative claims the remaining $75 will be committed to ad_34 to fully utilize the budget, but the structured data already allocates $75 to ad_34 and lists $75  | ok |
| case_299 | PASS | ok | ok | ok |
| case_300 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_302 | PASS | ok | ok | ok |
| case_303 | PASS | ok | ok | ok |
| case_304 | PASS | ok | ok | ok |
| case_305 | PASS | ok | ok | ok |
| case_306 | PASS | ok | ok | ok |
| case_307 | PASS | ok | ok | ok |
| case_308 | PASS | ok | ok | ok |
| case_309 | PASS | ok | ok | ok |
| case_311 | PASS | ok | ok | ok |
| case_312 | PASS | ok | ok | ok |
| case_313 | WARN | ok | WARN: LLM judge: Ad_84 is unallocated due to its secondary metric (14.95%) exceeding the limit, but the narrative claims it is unallocated due to not satisfying the creative cle | ok |
| case_314 | PASS | ok | ok | ok |
| case_315 | PASS | ok | ok | ok |
| case_316 | PASS | ok | ok | ok |
| case_317 | PASS | ok | ok | ok |
| case_318 | PASS | ok | ok | ok |
| case_319 | PASS | ok | ok | ok |
| case_320 | WARN | ok | WARN: LLM judge: Narrative states ad_118 is unallocated and not yet funded, yet the structured allocations list ad_118 with $85 allocated. This contradicts the claim that ad_118 | ok |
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
| case_333 | PASS | ok | ok | ok |
| case_334 | PASS | ok | ok | ok |
| case_335 | PASS | ok | ok | ok |
| case_336 | PASS | ok | ok | ok |
| case_337 | PASS | ok | ok | ok |
| case_339 | PASS | ok | ok | ok |
| case_340 | PASS | ok | ok | ok |
| case_342 | PASS | ok | ok | ok |
| case_343 | PASS | ok | ok | ok |
| case_346 | PASS | ok | ok | ok |
| case_347 | PASS | ok | ok | ok |
| case_348 | PASS | ok | ok | ok |
| case_349 | WARN | ok | WARN: LLM judge: Ad_24 did not meet the secondary limit of 80% intended audience share of delivered guides, but it was still allocated $140. | ok |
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
| case_364 | PASS | ok | ok | ok |
| case_365 | PASS | ok | ok | ok |
| case_366 | PASS | ok | ok | ok |
| case_367 | PASS | ok | ok | ok |
| case_370 | PASS | ok | ok | ok |
| case_371 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_372 | PASS | ok | ok | ok |
| case_374 | WARN | ok | WARN: LLM judge: The rationale states the remaining $37 can be used for a separate test slot, but the structured fields show this amount as 'unallocated', not allocated to a tes<br>WARN: LLM judge: The rationale mentions placements in 'Mumbai and Delhi NCR', which are not present in the structured scope IDs (scope_305, scope_306). | ok |
| case_375 | WARN | ok | WARN: LLM judge: The rationale claims 'The budget is fully allocated', but the structured fields show $15 is unallocated (82 + 48 = 130, budget is 145). | ok |
| case_376 | PASS | ok | ok | ok |
| case_377 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_378 | PASS | ok | ok | ok |
| case_379 | WARN | ok | WARN: LLM judge: The rationale states 'the approved creative can go live today', implying an allocation or launch, but the structured fields show no allocations and the full bud | ok |
| case_380 | WARN | ok | WARN: LLM judge: The rationale states 'The remaining budget is unallocated', but the structured fields show unallocated is '0' and the full budget of $135 is allocated to ad_21. | ok |
| case_382 | WARN | ok | WARN: LLM judge: The rationale contains a contradictory statement: 'Ad_107 met the first-attempt assigned test link share secondary limit of 95%, but the secondary limit for the | ok |
| case_383 | PASS | ok | ok | ok |
| case_384 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_385 | WARN | ok | WARN: LLM judge: The rationale states 'the remaining $65 can be used for the ad_97', implying an allocation, but the structured fields show ad_97 has no allocation and the $65 i | ok |
| case_386 | PASS | ok | ok | ok |
| case_387 | WARN | ok | WARN: LLM judge: The rationale states ad_81 had a 'higher secondary rate (7.27%) compared to ad_82 (7.94%)', but 7.27% is lower than 7.94%. | ok |
| case_388 | WARN | ok | WARN: LLM judge: The rationale states ad_217 achieved a 'lower cost per outcome (7.38) compared to ad_216 (5.47)', but 7.38 is higher than 5.47.<br>WARN: LLM judge: The rationale claims 'No further creative changes are needed', but the findings explicitly recommend 'ad_217 is recommended for further testing' and provide a s | ok |
| case_389 | WARN | ok | WARN: LLM judge: The rationale states ad_54 'met the cost per outcome limit of $4.17', but the structured fields do not define a limit for the primary metric 'cost_per_outcome'; | ok |
| case_390 | WARN | ok | WARN: LLM judge: The rationale states 'No further testing is needed', but the primary metric for ad_117 is 'pending', implying the test is incomplete and results are not yet fin | ok |
| case_391 | PASS | ok | ok | ok |
| case_392 | WARN | ok | WARN: LLM judge: The rationale states ad_25 'was not funded', but the structured allocations show ad_25 received an allocation of $45. | ok |
| case_393 | PASS | ok | ok | ok |
| case_394 | PASS | ok | ok | ok |
| case_395 | PASS | ok | ok | ok |
| case_396 | WARN | ok | WARN: LLM judge: The rationale states ad_47 'was not funded', but the structured allocations show ad_47 received an allocation of $35.<br>WARN: LLM judge: The rationale cites ad_47's cost per outcome as 5.26, which corresponds to scope_898, but the allocation for ad_47 is in scope_899 where the cost per outcome is | ok |
| case_397 | WARN | ok | WARN: LLM judge: The rationale states 'The creative clearance for ad_209 was not satisfied, so it was excluded', but the structured fields show ad_209 has 'confirmed' metrics, i | ok |
| case_398 | WARN | ok | WARN: LLM judge: The rationale states 'The test is not needed', but the presence of metrics for both ad_135 and ad_136 implies a test was conducted or is ongoing, and the ration | ok |
| case_399 | PASS | ok | ok | ok |
| case_400 | WARN | ok | WARN: LLM judge: The rationale states 'The test is not needed', but the presence of metrics for both ad_46 and ad_47 implies a test was conducted or is ongoing, and the rational | ok |
| case_401 | WARN | ok | WARN: LLM judge: The finding states 'product demo first stays <= 6.03%', but 6.03 is the cost_per_outcome value for ad_47, not a limit for the secondary metric 'failed_guide_del | ok |
| case_402 | PASS | ok | ok | ok |
| case_404 | PASS | ok | ok | ok |
| case_406 | PASS | ok | ok | ok |
| case_407 | PASS | ok | ok | ok |
| case_408 | PASS | ok | ok | ok |
| case_409 | PASS | ok | ok | ok |
| case_411 | PASS | ok | ok | ok |
| case_412 | PASS | ok | ok | ok |
| case_413 | PASS | ok | ok | ok |
| case_414 | PASS | ok | ok | ok |
| case_415 | PASS | ok | ok | ok |
| case_416 | PASS | ok | ok | ok |
| case_417 | PASS | ok | ok | ok |
| case_418 | PASS | ok | ok | ok |
| case_419 | PASS | ok | ok | ok |
| case_421 | PASS | ok | ok | ok |
| case_422 | PASS | ok | ok | ok |
| case_423 | PASS | ok | ok | ok |
| case_424 | PASS | ok | ok | ok |
| case_425 | PASS | ok | ok | ok |
| case_426 | WARN | ok | WARN: LLM judge: Ad_23's secondary metric of 10.17% rejected eligible area claim rate fails to meet the limit of 8% | ok |
| case_427 | PASS | ok | ok | ok |
| case_429 | WARN | ok | WARN: LLM judge: Ad_107's secondary metric of 93.0% first_attempt_assigned_test_link_share fails to meet the limit of 94%<br>WARN: LLM judge: Ad_108's secondary metric of 92.0% first_attempt_assigned_test_link_share fails to meet the limit of 94% | ok |
| case_430 | PASS | ok | ok | ok |
| case_431 | PASS | ok | ok | ok |
| case_432 | PASS | ok | ok | ok |
| case_433 | PASS | ok | ok | ok |
| case_434 | PASS | ok | ok | ok |
| case_435 | PASS | ok | ok | ok |
| case_436 | PASS | ok | ok | ok |
| case_437 | WARN | ok | WARN: LLM judge: Ad_183's secondary rate is pending, and it did not meet the limit of 10% for the featured_bar_substitution_rate. | ok |
| case_438 | PASS | ok | ok | ok |
| case_440 | WARN | ok | WARN: LLM judge: The rationale states ad_28 has a 'lower secondary metric of 7.69%' compared to ad_29, but the structured fields show ad_29 has a lower secondary metric (7.46%)  | ok |
| case_441 | PASS | ok | ok | ok |
| case_442 | PASS | ok | ok | ok |
| case_443 | PASS | ok | ok | ok |
| case_444 | PASS | ok | ok | ok |
| case_446 | WARN | ok | WARN: LLM judge: The rationale states ad_102 has a 'lower cost per outcome (CPO) of $5.05' compared to ad_101, but the structured fields show ad_101 (in scope_323) has a lower C | ok |
| case_447 | PASS | ok | ok | ok |
| case_448 | PASS | ok | ok | ok |
| case_449 | PASS | ok | ok | ok |
| case_450 | PASS | ok | ok | ok |
| case_451 | PASS | ok | ok | ok |
| case_452 | PASS | ok | ok | ok |
| case_453 | WARN | ok | WARN: LLM judge: Ad 'ad_97' was excluded due to its secondary metric of 11.00% failing the limit, but it is not mentioned in the structured fields. | ok |
| case_454 | PASS | ok | ok | ok |
| case_455 | PASS | ok | ok | ok |
| case_456 | PASS | ok | ok | ok |
| case_457 | PASS | ok | ok | ok |
| case_458 | PASS | ok | ok | ok |
| case_459 | WARN | ok | WARN: LLM judge: Both ads did not meet the primary cost per outcome limit, but this is not reflected in the structured fields. | ok |
| case_460 | PASS | ok | ok | ok |
| case_461 | PASS | ok | ok | ok |
| case_462 | PASS | ok | ok | ok |
| case_463 | PASS | ok | ok | ok |
| case_464 | WARN | ok | WARN: LLM judge: The rationale states the secondary limit is 'not met', but the structured fields show 'meets_limit': true (3.33% <= 6%). | ok |
| case_465 | WARN | ok | WARN: LLM judge: The rationale claims ad_38 has a 'lower CPO' than ad_37, but the structured fields show ad_38 CPO is $11.14 and ad_37 CPO is $7.04 (ad_37 is lower).<br>WARN: LLM judge: The rationale states the secondary limit is 'not met by either ad', but the structured fields show 'meets_limit': true for both ad_37 (6.25% <= 8%) and ad_38 (5 | ok |
| case_466 | PASS | ok | ok | ok |
| case_467 | PASS | ok | ok | ok |
| case_468 | PASS | ok | ok | ok |
| case_469 | PASS | ok | ok | ok |
| case_470 | PASS | ok | ok | ok |
| case_471 | PASS | ok | ok | ok |
| case_472 | PASS | ok | ok | ok |
| case_473 | WARN | ok | WARN: LLM judge: The rationale states ad_38 'performed better, lowering the cost per outcome to $14.10' compared to ad_37 at $8.06, but a higher cost per outcome ($14.10 > $8.06 | ok |
| case_474 | PASS | ok | ok | ok |
| case_477 | WARN | ok | WARN: LLM judge: The rationale states 'Ad_12... is not funded', but the structured allocations show ad_12 received $73.<br>WARN: LLM judge: The rationale states ad_12 'does not meet the criteria', but the structured fields show its secondary metric (7.14%) meets the limit (<= 10%) and it has confirm | ok |
| case_479 | PASS | ok | ok | ok |
| case_480 | PASS | ok | ok | ok |
| case_481 | PASS | ok | ok | ok |
| case_482 | PASS | ok | ok | ok |
| case_483 | PASS | ok | ok | ok |
| case_484 | PASS | ok | ok | ok |
| case_485 | PASS | ok | ok | ok |
| case_486 | PASS | ok | ok | ok |
| case_487 | PASS | ok | ok | ok |
| case_488 | PASS | ok | ok | ok |
| case_490 | PASS | ok | ok | ok |
| case_491 | PASS | ok | ok | ok |
| case_492 | PASS | ok | ok | ok |
| case_494 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_495 | PASS | ok | ok | ok |
| case_497 | PASS | ok | ok | ok |
| case_498 | PASS | ok | ok | ok |
| case_499 | PASS | ok | ok | ok |
| case_500 | PASS | ok | ok | ok |
| case_501 | PASS | ok | ok | ok |
| case_502 | PASS | ok | ok | ok |
| case_503 | WARN | ok | WARN: LLM judge: The ad_186 is incorrectly allocated $125, as the total budget is $125 and only one ad is allocated. The correct allocation should be the entire budget to either | ok |
| case_505 | PASS | ok | ok | ok |
| case_507 | PASS | ok | ok | ok |
| case_510 | PASS | ok | ok | ok |
| case_512 | WARN | ok | WARN: LLM judge: The ad_11 is incorrectly allocated $62 in 'scope_980' and $35 in 'scope_981', while the total budget is $125. The correct allocation should be the entire budget | ok |
| case_513 | PASS | ok | ok | ok |
| case_514 | PASS | ok | ok | ok |
| case_515 | PASS | ok | ok | ok |
| case_516 | WARN | ok | WARN: LLM judge: The ad_11 is incorrectly allocated the full $125, while ad_09 is excluded. The budget should be allocated to the ad that meets the objective and secondary limit | ok |
| case_517 | PASS | ok | ok | ok |
| case_518 | PASS | ok | ok | ok |
| case_519 | PASS | ok | ok | ok |
| case_520 | PASS | ok | ok | ok |
| case_521 | PASS | ok | ok | ok |
| case_522 | WARN | ok | WARN: LLM judge: The ad_93 is incorrectly allocated $62, as the total budget is $125 and only one ad is allocated. The correct allocation should be the entire budget to either a | ok |
| case_523 | PASS | ok | ok | ok |
| case_525 | PASS | ok | ok | ok |
| case_526 | PASS | ok | ok | ok |
| case_528 | PASS | ok | ok | ok |
| case_529 | PASS | ok | ok | ok |
| case_531 | PASS | ok | ok | ok |
| case_532 | PASS | ok | ok | ok |
| case_533 | WARN | ok | WARN: LLM judge: Ad_45 is not listed in the allocations but is included in the metrics and violates the secondary limit. | ok |
| case_534 | PASS | ok | ok | ok |
| case_535 | PASS | ok | ok | ok |
| case_536 | PASS | ok | ok | ok |
| case_537 | PASS | ok | ok | ok |
| case_538 | PASS | ok | ok | ok |
| case_539 | PASS | ok | ok | ok |
| case_541 | PASS | ok | ok | ok |
| case_542 | WARN | ok | WARN: LLM judge: Ad_107 is not listed in the allocations but is included in the metrics and violates the secondary limit. | ok |
| case_543 | PASS | ok | ok | ok |
| case_544 | PASS | ok | ok | ok |
| case_545 | PASS | ok | ok | ok |
| case_546 | PASS | ok | ok | ok |
| case_547 | PASS | ok | ok | ok |
| case_548 | PASS | ok | ok | ok |
| case_550 | PASS | ok | ok | ok |
| case_551 | WARN | ok | WARN: LLM judge: Ad_135 is not listed in the allocations but is included in the metrics and violates the secondary limit. | ok |
| case_552 | PASS | ok | ok | ok |
| case_553 | PASS | ok | ok | ok |
| case_554 | PASS | ok | ok | ok |
| case_555 | PASS | ok | ok | ok |
| case_556 | PASS | ok | ok | ok |
| case_557 | PASS | ok | ok | ok |
| case_559 | PASS | ok | ok | ok |
| case_561 | PASS | ok | ok | ok |
| case_562 | PASS | ok | ok | ok |
| case_565 | PASS | ok | ok | ok |
| case_567 | PASS | ok | ok | ok |
| case_568 | PASS | ok | ok | ok |
| case_569 | PASS | ok | ok | ok |
| case_570 | PASS | ok | ok | ok |
| case_571 | PASS | ok | ok | ok |
| case_572 | PASS | ok | ok | ok |
| case_573 | PASS | ok | ok | ok |
| case_574 | PASS | ok | ok | ok |
| case_575 | PASS | ok | ok | ok |
| case_576 | PASS | ok | ok | ok |
| case_577 | PASS | ok | ok | ok |
| case_578 | PASS | ok | ok | ok |
| case_579 | PASS | ok | ok | ok |
| case_580 | PASS | ok | ok | ok |
| case_581 | PASS | ok | ok | ok |
| case_582 | PASS | ok | ok | ok |
| case_584 | PASS | ok | ok | ok |
| case_585 | PASS | ok | ok | ok |
| case_586 | PASS | ok | ok | ok |
| case_587 | PASS | ok | ok | ok |
| case_588 | PASS | ok | ok | ok |
| case_589 | PASS | ok | ok | ok |
| case_590 | PASS | ok | ok | ok |
| case_591 | PASS | ok | ok | ok |
| case_592 | PASS | ok | ok | ok |
| case_593 | PASS | ok | ok | ok |
| case_595 | PASS | ok | ok | ok |
| case_596 | PASS | ok | ok | ok |
| case_597 | PASS | ok | ok | ok |
| case_598 | PASS | ok | ok | ok |
| case_599 | PASS | ok | ok | ok |
| case_600 | PASS | ok | ok | ok |
| case_601 | WARN | ok | WARN: question mentions a test/comparison but none reported | ok |
| case_602 | PASS | ok | ok | ok |
| case_603 | PASS | ok | ok | ok |
| case_604 | PASS | ok | ok | ok |
| case_605 | PASS | ok | ok | ok |
| case_606 | PASS | ok | ok | ok |
| case_607 | PASS | ok | ok | ok |
| case_608 | PASS | ok | ok | ok |
| case_609 | PASS | ok | ok | ok |
| case_610 | PASS | ok | ok | ok |
| case_611 | PASS | ok | ok | ok |
| case_612 | PASS | ok | ok | ok |
| case_613 | PASS | ok | ok | ok |
| case_614 | PASS | ok | ok | ok |
| case_617 | PASS | ok | ok | ok |
| case_618 | WARN | ok | WARN: LLM judge: The ad_45 secondary metric, eligible_fold8_return_rate, is confirmed to be 15%, which fails the <= 10% limit. | ok |
| case_619 | PASS | ok | ok | ok |
| case_620 | PASS | ok | ok | ok |
| case_621 | PASS | ok | ok | ok |
| case_622 | PASS | ok | ok | ok |
| case_624 | PASS | ok | ok | ok |
| case_625 | PASS | ok | ok | ok |
| case_626 | PASS | ok | ok | ok |
| case_627 | PASS | ok | ok | ok |
| case_628 | PASS | ok | ok | ok |
| case_629 | WARN | ok | WARN: LLM judge: Ad_76's secondary metric of 15.07% is above the limit of 18%. | ok |
| case_631 | PASS | ok | ok | ok |
| case_632 | PASS | ok | ok | ok |
| case_634 | PASS | ok | ok | ok |
| case_635 | PASS | ok | ok | ok |
| case_638 | PASS | ok | ok | ok |
| case_639 | PASS | ok | ok | ok |
| case_640 | PASS | ok | ok | ok |
| case_641 | PASS | ok | ok | ok |
| case_642 | PASS | ok | ok | ok |
| case_643 | WARN | ok | WARN: LLM judge: The secondary metric `live_mode_misrouting_rate` for `ad_191` is `null` and marked as `pending`, which contradicts the statement that the metric must be confirm | ok |
