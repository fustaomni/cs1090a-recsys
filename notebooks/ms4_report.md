<!-- seas logo -->

# Who Will Like It, and How Sure Are We? Predicting Future MovieLens 1M Ratings

**CS1090A Introduction to Data Science · Milestone 4 Final Report**<br/>
**Harvard University**<br/>
**Fall 2026**<br/>
**Instructors**: Pavlos Protopapas, Kevin Rader, and Chris Gumb<br/>
**TF mentor**: Sukanya Krishna<br/>
**Canvas project group 34**: Thanh Phong Le and Sandra Palomo

### Original research question

Can a carefully tuned, leakage-safe pipeline predict the next rating a user submits on MovieLens 1M
better than a well-tuned simple baseline, and can it show that with honest intervals?

<hr style="height:2.4pt">

## Background and Motivation

Recommender systems decide much of what people watch, read and buy. A streaming service that can
predict how much a viewer will like a movie it has never shown them can rank its catalogue for that
person, and a small gain in accuracy compounds across millions of recommendations every day. The
rating-prediction problem behind those rankings is also one of the cleanest testbeds in applied
machine learning: the data are explicit, the target is a number on a fixed scale, and every
prediction can be checked against what the user actually said.

Our project studies that problem on MovieLens 1M, the public research dataset released by the
GroupLens lab at the University of Minnesota: explicit star ratings that thousands of users gave to
thousands of movies, each stamped with the moment it was submitted. It is the standard benchmark for
rating prediction, and its timestamps let us train on the past and predict the future, as a deployed
system must.

Our motivation is less to chase the lowest error than to find out which simple, interpretable ideas
genuinely help, for whom, and by how much, with an honest interval attached to every claim. An
average over all ratings can hide a model that fails newcomers, so we report warm users, new users
and new movies separately.

## Problem Statement

The learning problem is supervised regression. Given a user and a movie, we predict the star
rating, on the one-to-five scale, that the user will give the movie. The inputs available at
prediction time are the identities of the user and the movie and every rating submitted before the
prediction moment; nothing that happens afterwards may be used. The target is the observed star
rating.

We judge predictions by root mean squared error (RMSE), the metric the field has used since the
Netflix Prize, and report mean absolute error (MAE) beside it because it is less dominated by a few
large misses. Both are computed on held-out ratings that were submitted after every rating used for
training, so a good score means the model generalises forward in time.

Our research question is: does a regularised bias model, which learns how far each user and each
movie sits from the global average, predict future ratings more accurately than the simple
baselines a practitioner would try first, and does any gain hold for users the model has never
seen? Two sub-questions follow. Does the regularisation itself matter, compared with fitting the
same biases without a penalty? And where does the model fail, by the length of a user's history and
by star level?

We fixed the split, the metrics, the comparison models and the decision rule before looking at any
test result, and we wrote the decision rule down as a threshold on the paired difference in RMSE
together with its interval. This pre-registration protects the conclusions from being tuned,
consciously or not, to the very data they are judged on.

## Data and EDA

MovieLens 1M arrives as three tables: ratings (user, movie, stars and timestamp), users (gender, age
band, occupation and postcode) and movies (title and genres). After loading, we joined the tables,
checked every key, confirmed that every rating is a whole number of stars between one and five and
that no user rated the same movie twice, and found no missing values in the columns we use.

The split is global and temporal. Every rating is ordered by its submission time. The
{{/windows/test|,}} ratings submitted from {{/cuts/test|date}} on form the test window, which is read
once, at the end. The {{/windows/train plus /windows/validation|,}} earlier ratings are split again
in time: the last eighth of them, {{/windows/validation|,}} ratings submitted from
{{/cuts/validation|date}} up to the test cut, form the validation window used for tuning, and the
{{/windows/train|,}} ratings before that form the training window. No rating in a later window was
submitted before any rating in an earlier one.

Three findings from the exploration shaped the models. First, ratings are skewed towards the top of
the scale: four stars is the most common rating and one star the least common, so a model that
shrinks its predictions towards the average will be most wrong on the low ratings that matter most
for avoiding bad recommendations.

Second, popularity is extremely uneven. {{/per_movie/under_20|,}} of the {{/per_movie/movies|,}}
movies in the training window have fewer than twenty ratings, and the median movie has
{{/per_movie/median}}. The spread of movie means shrinks as the number of ratings grows: the standard
deviation of the means is {{/movie_mean_spread/from=1/sd_of_means|.2f}} stars for movies with one to
four ratings, {{/movie_mean_spread/from=20/sd_of_means|.2f}} for twenty to ninety-nine, and
{{/movie_mean_spread/from=500/sd_of_means|.2f}} for movies with five hundred or more. Much of a
sparse movie's distance from the average is therefore noise, which is the statistical argument for
shrinking each movie's estimate towards the global mean.

Third, time changes who is in the data. {{/validation_buckets/new-user|,}} of the
{{/windows/validation|,}} validation ratings ({{/validation_buckets/new-user over /windows/validation|.1%}})
come from users with no rating in the training window, and {{/validation_buckets/warm|,}} are warm,
while new movies are almost absent ({{/validation_buckets/new-movie}} new-movie and
{{/validation_buckets/both-new}} both-new ratings). A random split would have hidden this, because
nearly every user would appear in training. Under a temporal split the cold-start problem for users
is not a corner case but a large share of the evaluation, so we report every result for each group
as well as overall.

## Methods and Models

We compare a ladder of models of increasing flexibility, each fitted only on the training window.
The global mean predicts the average training rating for every pair; it is the floor any model must
beat. The movie mean predicts each movie's average training rating, falling back to the global mean
for a movie with no ratings; it captures differences in quality between movies but ignores users
entirely. The unpenalised bias model writes a prediction as the global mean plus a user bias plus a
movie bias, and fits the biases by least squares with no penalty. The ridge bias baseline is the
same model with a ridge penalty on each set of biases: a user's bias is shrunk towards zero more
strongly the fewer ratings that user has, and likewise for movies. Two penalties, λ_user and
λ_movie, control the strength of that shrinkage. We fit the model by alternating closed-form
updates of the user biases and the movie biases until the training loss stops changing.

We tuned the two penalties by a grid search on the validation window, never on the test window.
Tuning chose λ_user = {{/chosen/lam_user|.0f}} and λ_movie = {{/chosen/lam_movie|.0f}}. The chosen
penalties were then frozen before the test window was read.

Uncertainty is part of every comparison. Ratings from the same user are not independent, so a naive
standard error on a difference in RMSE would be far too small. We report each comparison as a paired
difference with a ninety-five percent interval from a user-level bootstrap: we resample users with
replacement, recompute both models' RMSE on the resampled ratings, and take percentiles of the
difference. A difference whose interval excludes zero is one the data support; a difference whose
interval includes zero is not, however large its point estimate looks.

In this milestone we added two pre-specified diagnostics. A sign-flip permutation test asks whether
the improvement of one model over another is consistent across users rather than driven by a few of
them: it flips the sign of each user's mean loss difference at random and compares the observed mean
with that null distribution. A calibration diagnostic checks whether predictions are on the right
scale by relating observed ratings to predicted ones. Both are implemented as tested functions, and
each feeds a policy gate that refuses any conclusion its evidence does not support.

Model 15, our challenger, is a gated mixture of experts. Its experts are the global mean, the user
mean, the movie mean and the ridge bias baseline, and a softmax gate weighs them for each rating
from how many earlier ratings its user and its movie have. We chose it because Milestone 3 showed
the baseline failing where history is short: for new users it was no better than the movie mean. A
model that leans on different experts for different histories is the direct response to that
failure. The gate is fitted on the earlier half of the validation window and scored on the later
half; the test window remains unread.

## Results and Interpretation

Overall, the ridge bias baseline lowers the validation RMSE from
{{/scores/global mean/overall/rmse|.3f}} for the global mean to
{{/scores/ridge bias baseline/overall/rmse|.3f}}, which is {{/baseline_gain_over_mean_percent|.1f}}
percent lower, and the MAE from {{/scores/global mean/overall/mae|.3f}} to
{{/scores/ridge bias baseline/overall/mae|.3f}}. The paired difference in RMSE is
{{/intervals/all validation ratings: baseline minus global mean/difference|.3f}}, with a
ninety-five percent interval of
[{{/intervals/all validation ratings: baseline minus global mean/low|.3f}},
{{/intervals/all validation ratings: baseline minus global mean/high|.3f}}] across
{{/intervals/all validation ratings: baseline minus global mean/users|.0f}} validation users. The
baseline also beats the movie mean, with a difference of
{{/intervals/all validation ratings: baseline minus movie mean/difference|.3f}} and an interval of
[{{/intervals/all validation ratings: baseline minus movie mean/low|.3f}},
{{/intervals/all validation ratings: baseline minus movie mean/high|.3f}}]. Both intervals lie
entirely below zero, so the improvement is not an accident of which users happened to be sampled.

For warm users, who appear in the training window, the baseline is the best of the models we
compared: its RMSE is {{/scores/ridge bias baseline/buckets/warm/rmse|.3f}} against
{{/scores/global mean/buckets/warm/rmse|.3f}} for the global mean and
{{/scores/bias, no penalty/buckets/warm/rmse|.3f}} for the unpenalised fit. The gap to the
unpenalised fit is the value of regularisation: shrinking the biases of sparse users removes noise
that the unpenalised model memorises.

New users tell a different story. For the
{{/validation_buckets/new-user over /windows/validation|.1%}} of validation ratings from users with
no training history, the baseline has no user bias to apply and falls back on the movie bias. Its
RMSE there is {{/scores/ridge bias baseline/buckets/new-user/rmse|.3f}} against
{{/scores/movie mean/buckets/new-user/rmse|.3f}} for the movie mean, a difference of
{{/intervals/new users: baseline minus movie mean/difference|+.4f}} whose interval,
[{{/intervals/new users: baseline minus movie mean/low|+.4f}},
{{/intervals/new users: baseline minus movie mean/high|+.4f}}], includes zero. Against the global
mean the new-user difference is {{/intervals/new users: baseline minus global mean/difference|.3f}}
([{{/intervals/new users: baseline minus global mean/low|.3f}},
{{/intervals/new users: baseline minus global mean/high|.3f}}]). For newcomers, then, everything the
model knows comes from the movie side, and it does no better than simply ranking movies by their
average rating.

By star level, the baseline pulls its predictions towards the middle of the scale: its RMSE is
{{/scores/ridge bias baseline/per_star/4/rmse|.2f}} on four-star but
{{/scores/ridge bias baseline/per_star/1/rmse|.2f}} on one-star ratings, and averaged over the five
star levels with equal weight it is no better than the unpenalised fit
({{/scores/ridge bias baseline/macro_star/rmse|.3f}} against
{{/scores/bias, no penalty/macro_star/rmse|.3f}}).

Model 15 nearly ties the baseline. On the {{/model_15/held|,}} later validation ratings its RMSE is
{{/model_15/scores/model 15/overall/rmse|.4f}} against
{{/model_15/scores/ridge bias baseline/overall/rmse|.4f}}, and its MAE is
{{/model_15/scores/model 15/overall/mae|.4f}} against
{{/model_15/scores/ridge bias baseline/overall/mae|.4f}}. The paired RMSE difference is
{{/model_15/interval/difference|+.5f}}, interval [{{/model_15/interval/low|+.5f}},
{{/model_15/interval/high|+.5f}}], and the sign-flip test gives p =
{{/model_15/sign_flip/p_value|.4f}}. The gain is consistent across users but its interval reaches
zero, so our pre-registered rule records {{/model_15/verdict}}. The gate shows why the errors are not
lower: it gives the baseline {{/model_15/routing/new user/ridge bias baseline|.0%}} of its weight for
new users and {{/model_15/routing/returning user/ridge bias baseline|.0%}} for returning users. A
mixture can only average its experts, and when one expert is best almost everywhere the best mixture
is almost that expert; averaging in weaker experts also nudges MAE up. Its one extra signal is the
movie mean for new users, given {{/model_15/routing/new user/movie mean|.0%}} of the weight.

<!-- figure: model_15_gate_loss -->

<!-- figure: model_15_rmse_by_bucket -->

## Conclusions and Discussion

The answer to our research question is a qualified yes. A regularised bias model predicts future
ratings more accurately than the global mean and the movie mean, the gain is supported by
user-level intervals that exclude zero, and regularisation is what makes it work for warm users.
The qualification matters just as much: for users the model has never seen, its advantage over the
movie mean vanishes, and those users make up a large share of the ratings a real system receives
in any later period.

Model 15 did not change that answer: its gate learned to defer to the baseline, so its gain was too
small to call. Combining models helps only when some expert beats the baseline somewhere, such as a
newcomer model built on demographics and genres.

Three limitations bound these conclusions. The evaluation uses a single temporal split, so the
results describe one moment in the life of the service rather than an average over many. The
dataset is old and drawn from one website, so its users and its tastes may not represent a modern
audience. And the bias model, by construction, cannot express taste: it knows that a user is
generous and that a movie is popular, but not that this user loves this kind of movie.

The next steps follow directly from the failures we measured. A model of interactions between user
and movie factors, such as matrix factorisation or a crossed random-effects model, could capture
taste. A cold-start component that uses the demographic and genre information we already clean could
help new users. Rolling evaluation over several later windows would show whether the gains we report
are stable over time.

## Broader Impact

Rating prediction sounds harmless, but recommenders shape what people see. A model that serves warm
users well and newcomers poorly gives the best experience to the people the platform already knows,
which can entrench existing audiences and make it harder for new users to find what they like. Our
results make that gap visible rather than hiding it in an average, which is the first step towards
fixing it.

The movie side carries its own risk. Shrinking sparse movies towards the global mean is
statistically sound, but it also means that movies with few ratings are predicted as unremarkable
and may be recommended less. Any deployment of models like ours should monitor exposure by
popularity as well as accuracy. MovieLens users also shared demographic data; we did not use it for
prediction, and any future use of it would need care to avoid encoding sensitive attributes into
recommendations.

## References and the use of AI

- F. Maxwell Harper and Joseph A. Konstan. The MovieLens Datasets: History and Context. ACM
  Transactions on Interactive Intelligent Systems, 2015.
- Yehuda Koren. Factorization Meets the Neighborhood: a Multifaceted Collaborative Filtering Model.
  KDD, 2008.
- Yehuda Koren, Robert Bell and Chris Volinsky. Matrix Factorization Techniques for Recommender
  Systems. IEEE Computer, 2009.
- Bradley Efron and Robert Tibshirani. An Introduction to the Bootstrap. Chapman and Hall, 1993.
- Phillip Good. Permutation, Parametric and Bootstrap Tests of Hypotheses. Springer, 2005.

Use of AI. We used an AI coding assistant to help draft code, tests and the first version of this
report's prose. Every model, number and claim was checked by the team against the code and the run
that produced it, and every number in the report is filled from that run rather than typed.
