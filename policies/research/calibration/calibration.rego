# METADATA
# title: research_calibration
# description: A model whose calibration slope and intercept reject (1, 0) at the declared level is flagged (A.243).
package research.calibration

import rego.v1

check := input.calibration

# METADATA
# title: The calibration evidence must be supplied
# custom:
#   code: ERR_CALIBRATION_INPUT_MISSING
deny contains denial if {
	not input.calibration
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": "no calibration evidence was supplied",
	}
}

strata contains stratum if {
	some stratum in array.concat([check.evidence.pooled], check.evidence.by_activity)
}

# METADATA
# title: Predictions are calibrated, pooled and in every activity stratum
# custom:
#   code: ERR_CALIBRATION_MISCALIBRATED
deny contains denial if {
	some stratum in strata
	stratum.p_value < check.level
	denial := {
		"code": rego.metadata.rule().custom.code,
		"message": sprintf("%s: slope %.3f, intercept %.3f reject (1, 0) at p = %.4g < %v", [stratum.stratum, stratum.slope, stratum.intercept, stratum.p_value, check.level]),
	}
}
