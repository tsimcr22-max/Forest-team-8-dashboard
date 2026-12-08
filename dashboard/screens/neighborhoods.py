"""Screen 2, Neighborhoods: where trips were lost, where revenue held up, and
which neighborhoods are not worth the effort."""


def show() -> None:
    """Draw the Neighborhoods screen as design.md draws it (questions 3 to 5),
    for all boroughs. The borough map is Issue #22.

    Four number tiles; trips lost and revenue lost as two ranked bars (losses
    drawn as positive lengths); revenue change as ranked bars, in fractions
    (0.345 is +34.5%); and a table of the flagged neighborhoods, lowest first,
    with the columns Neighborhood, Borough, Revenue per mile ("$4.27") and
    Below company ("-30.2%"). The figures come from metrics.neighborhood_losses,
    metrics.neighborhood_revenue_held_up and
    metrics.neighborhood_revenue_per_mile.
    """
    raise NotImplementedError("Issue #19")
