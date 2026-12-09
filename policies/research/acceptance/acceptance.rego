# METADATA
# title: research_acceptance
# description: A conclusion is stated only from evidence the declared policy can judge (A.285).
package research.acceptance

import rego.v1

evidence := input.acceptance

# METADATA
# title: The acceptance evidence is supplied, never assumed
# custom:
#   code: ERR_ACCEPTANCE_INPUT_MISSING
deny contains denial if {
	not input.acceptance
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "no acceptance input: absent evidence would read as a conclusion",
	}
}

# METADATA
# title: A leaking split supports no conclusion
# custom:
#   code: ERR_ACCEPTANCE_LEAKING
deny contains denial if {
	evidence.leaking
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("%s was compared on a leaking split", [evidence.comparison.model_id]),
	}
}

# METADATA
# title: Only reproduced evidence supports a conclusion
# custom:
#   code: ERR_ACCEPTANCE_UNREPRODUCED
deny contains denial if {
	not evidence.reproduced
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("%s's evidence was never reproduced", [evidence.comparison.model_id]),
	}
}

# METADATA
# title: Evidence is built under the declared protocol
# custom:
#   code: ERR_ACCEPTANCE_PROTOCOL_UNDECLARED
deny contains denial if {
	evidence.protocol_digest != evidence.declared_protocol_digest
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("evidence names protocol %s, not the declared one", [evidence.protocol_digest]),
	}
}

# METADATA
# title: No claim that a recommendation changed user behaviour
# custom:
#   code: ERR_ACCEPTANCE_BEHAVIOUR_CLAIM
deny contains denial if {
	evidence.claims_behaviour_change
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "an offline evaluation cannot show that a recommendation changed behaviour",
	}
}

threshold := evidence.policy.practical_threshold

significant if evidence.comparison.p_value < evidence.policy.significance_level

verdict := "supported" if {
	evidence.comparison.low > threshold
	significant
} else := "not-supported" if {
	evidence.comparison.high < threshold
} else := evidence.policy.disagreement if {
	evidence.comparison.low > threshold
} else := "inconclusive"
