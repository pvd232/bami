"""Verify centroids follow distinct-restart coverage and original assignments."""

import numpy as np
from bami.data.refit_control_programs import retained_centers


def test_retained_centers_use_all_members_and_distinct_restarts():
    candidates = np.array([[[1., 0.], [0.8, 0.6]], [[0., 1.], [0.6, 0.8]]], dtype=np.float32)
    assignments = np.array([[0, 0], [1, 0]], dtype=np.int32)
    ids, coverage, centers = retained_centers(candidates, assignments, .7)
    np.testing.assert_array_equal(ids, [0])
    np.testing.assert_array_equal(coverage, [1., .5])
    np.testing.assert_allclose(centers, [[.8, 1.4/3]])
