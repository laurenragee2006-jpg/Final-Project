"""
status_rules.py — The order lifecycle "state machine" in ONE place.

    Accepted → Scheduled → In-Progress → Ready To Ship → Shipped → Delivered
        │          │            │              │
        └──────────┴────────────┴──────────────┴──→ Cancelled (reason required)

Rules (approved in docs/PLAN.md):
  * Orders move FORWARD one step at a time: no skipping, no going back.
  * Cancelling is allowed from Accepted, Scheduled, In-Progress, or Ready To Ship.
    Shipped and Delivered orders can never be cancelled.
  * Delivered and Cancelled are FINAL: nothing can change after them.

Both the GUI (to build the status dropdown) and order_service.py (to check
every change before saving) read the table below, so the rules cannot drift
apart. Changing these rules requires approval (AGENTS.md).
"""

# The normal forward path, in order.
tplLifecycleStatuses = ("Accepted", "Scheduled", "In-Progress", "Ready To Ship", "Shipped", "Delivered")

# For each current status: the statuses it may change to next.
dctAllowedTransitions = {
    "Accepted": ("Scheduled", "Cancelled"),
    "Scheduled": ("In-Progress", "Cancelled"),
    "In-Progress": ("Ready To Ship", "Cancelled"),
    "Ready To Ship": ("Shipped", "Cancelled"),
    "Shipped": ("Delivered",),
    "Delivered": (),
    "Cancelled": (),
}

tplFinalStatuses = ("Delivered", "Cancelled")

# Named filter groups for the Orders screen. The dashboard's "Accepted Orders"
# card counts both statuses, so clicking it opens the list with this filter.
strAcceptedGroupFilter = "Accepted + Scheduled"
dctOrderFilterGroups = {strAcceptedGroupFilter: ("Accepted", "Scheduled")}
tplCancellableStatuses = ("Accepted", "Scheduled", "In-Progress", "Ready To Ship")


def getAllowedNextStatuses(strCurrentStatus):
    """Return the statuses an order may move to next (empty tuple if final)."""
    return dctAllowedTransitions.get(strCurrentStatus, ())


def getNextForwardStatus(strCurrentStatus):
    """Return the single next step on the normal path, or None (final/cancelled)."""
    for strStatus in getAllowedNextStatuses(strCurrentStatus):
        if strStatus != "Cancelled":
            return strStatus
    return None


def isFinalStatus(strStatus):
    return strStatus in tplFinalStatuses


def canCancel(strStatus):
    return strStatus in tplCancellableStatuses


def canTransition(strFromStatus, strToStatus):
    """True only if moving from strFromStatus to strToStatus follows the rules."""
    return strToStatus in getAllowedNextStatuses(strFromStatus)


def explainBlockedTransition(strFromStatus, strToStatus):
    """A plain-English reason why a change is not allowed (for error messages)."""
    if strFromStatus == strToStatus:
        return "The order is already {}.".format(strFromStatus)
    if isFinalStatus(strFromStatus):
        return "{} is a final status; this order can no longer change.".format(strFromStatus)
    if strToStatus == "Cancelled":
        return "Orders that are {} cannot be cancelled.".format(strFromStatus)
    if strFromStatus in tplLifecycleStatuses and strToStatus in tplLifecycleStatuses:
        intFrom = tplLifecycleStatuses.index(strFromStatus)
        intTo = tplLifecycleStatuses.index(strToStatus)
        if intTo < intFrom:
            return "Orders cannot move backward (from {} to {}).".format(strFromStatus, strToStatus)
        return ("Orders move one step at a time. From {} the next step is {}."
                .format(strFromStatus, getNextForwardStatus(strFromStatus)))
    return "Changing from {} to {} is not allowed.".format(strFromStatus, strToStatus)
