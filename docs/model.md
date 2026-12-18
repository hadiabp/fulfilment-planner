# Fulfilment planning model (version 1)

## Problem

A company has several warehouses and serves several customer regions. Every day the planner has to decide which warehouse ships to which region, how much stock to move between warehouses before it runs out, and how many trucks to send on each lane. Trucks have a fixed cost and a limited capacity, warehouses can only handle a limited number of units per day, and orders that are not shipped have to wait. The goal is to plan the next 14 days at the lowest total cost: truck costs, holding stock, and orders that wait.

This is hard because the number of trucks is an integer, so the problem is a mixed-integer program, and because the decisions are linked over time: stock that is shipped or moved today is not available tomorrow.

## Assumptions

- There is one product.
- Demand and incoming supply are known for the whole horizon.
- The planning horizon is 14 days.
- Demand that is not met does not disappear: it waits until a later day (backlog). Each unit that waits costs a fixed penalty per day.
- Transfers between warehouses arrive on the same day (no lead time).
- All trucks have the same capacity, and a truck serves only one lane (one warehouse to one region, or one warehouse to another warehouse).
- The handling limit of a warehouse counts only the units that leave it.

## Sets and parameters

| Symbol | Meaning |
|---|---|
| $W$ | warehouses |
| $R$ | customer regions |
| $T = \{1, \dots, 14\}$ | days |
| $d_{rt}$ | demand of region $r$ on day $t$ |
| $I_{w0}$ | stock at warehouse $w$ at the start |
| $u_{r0}$ | orders of region $r$ already waiting at the start (usually 0) |
| $s_{wt}$ | supply arriving at warehouse $w$ on day $t$ |
| $H_w$ | number of units warehouse $w$ can ship out per day |
| $Q$ | truck capacity |
| $f_{wr}$, $f_{ww'}$ | fixed cost of one truck on a lane |
| $h_w$ | cost of holding one unit at warehouse $w$ for one day |
| $p$ | penalty for one unit of demand that waits one day |

## Decision variables

| Variable | Meaning |
|---|---|
| $x_{wrt} \ge 0$ | units shipped from warehouse $w$ to region $r$ on day $t$ |
| $y_{ww't} \ge 0$ | units moved from warehouse $w$ to warehouse $w' \neq w$ on day $t$ |
| $I_{wt} \ge 0$ | stock at warehouse $w$ at the end of day $t$ |
| $u_{rt} \ge 0$ | orders of region $r$ still waiting at the end of day $t$ |
| $n_{wrt} \in \mathbb{Z}_{\ge 0}$ | trucks from warehouse $w$ to region $r$ on day $t$ |
| $m_{ww't} \in \mathbb{Z}_{\ge 0}$ | trucks from warehouse $w$ to warehouse $w'$ on day $t$ |

## Constraints

**Stock balance.** Stock at the end of the day is yesterday's stock, plus supply and transfers in, minus transfers out and shipments to regions:

$$
I_{wt} = I_{w,t-1} + s_{wt} + \sum_{w' \neq w} y_{w'wt} - \sum_{w' \neq w} y_{ww't} - \sum_{r \in R} x_{wrt} \qquad \forall w \in W,\ t \in T
$$

Because $I_{wt} \ge 0$, a warehouse can never ship more than it has.

**Demand with backlog.** Today's demand plus the orders still waiting from yesterday are either shipped today or keep waiting:

$$
d_{rt} + u_{r,t-1} = \sum_{w \in W} x_{wrt} + u_{rt} \qquad \forall r \in R,\ t \in T
$$

The equality also prevents shipping more than a region needs.

**Warehouse handling capacity.** Everything that leaves a warehouse on one day, to regions and to other warehouses, is limited:

$$
\sum_{r \in R} x_{wrt} + \sum_{w' \neq w} y_{ww't} \le H_w \qquad \forall w \in W,\ t \in T
$$

**Truck capacity.** The units on each lane have to fit in the trucks paid for on that lane:

$$
x_{wrt} \le Q\, n_{wrt} \qquad \forall w \in W,\ r \in R,\ t \in T
$$

$$
y_{ww't} \le Q\, m_{ww't} \qquad \forall w, w' \in W,\ w \neq w',\ t \in T
$$

Since trucks cost money, the solver uses the smallest number that fits: $n_{wrt} = \lceil x_{wrt} / Q \rceil$.

## Objective

Minimise holding cost, waiting cost and truck cost:

$$
\min \; \sum_{w,t} h_w I_{wt} \;+\; p \sum_{r,t} u_{rt} \;+\; \sum_{w,r,t} f_{wr}\, n_{wrt} \;+\; \sum_{t} \sum_{w \neq w'} f_{ww'}\, m_{ww't}
$$

An order that waits three days is counted three times in the waiting cost.

## Known limitations and next steps

- **One horizon only.** On the last day the model sees no future demand, so it lets stock run down. Next step: a rolling horizon (plan 14 days, carry out day 1, plan again) or a minimum stock at the end.
- **Orders can wait very long.** If $p$ is small compared with the truck cost, the model keeps small orders waiting until a truck is full, or until the horizon ends. Next step: a maximum waiting time $L$, or a penalty that grows with lateness, set by the planner.
- **Weak LP relaxation.** In the LP relaxation the truck counts become fractional ($n_{wrt} = x_{wrt}/Q$), so the relaxation underestimates truck cost and the MIP gap can be large. Next step: tighter formulations and valid inequalities.
- **One product.** Next step: several products sharing trucks and handling capacity.
- **No lead times.** Next step: transfers and shipments that take one or more days.
- **All trucks the same, one lane per truck.** Next step: different truck types, and routes with several stops.
- **Demand is known.** Next step: demand from a forecast, and scenarios for when it turns out higher or lower.
- **Later:** Lagrangian relaxation of the capacity constraints, and shadow prices that show what one extra unit of capacity is worth.
