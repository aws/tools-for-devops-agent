# Reachability decision

A resource is reachable from the internet only if all four checks pass.

## Checks

1. **Address**: the network interface has a public IPv4 address or an Elastic IP, or an internet-facing load balancer forwards to the resource. For IPv6, the subnet and interface have an IPv6 address and an egress or internet gateway path
2. **Route**: the subnet's route table, including the main route table if the subnet has no explicit association, has a route for `0.0.0.0/0` or `::/0` to an internet gateway. A route to a NAT gateway gives outbound access only
3. **Security group**: at least one attached group allows the traffic from the source
4. **Network ACL**: the subnet's network ACL allows the port inbound, and the ephemeral port range outbound for return traffic, with a matching allow before any deny

## Results

| Address | Route | Group | NACL | Result |
|---|---|---|---|---|
| Yes | Yes | Open | Allows | Reachable |
| Yes | Yes | Open | Denies | Latent, blocked by network ACL |
| Yes | No | Open | Any | Latent, no internet route |
| No | Any | Open | Any | Not reachable from the internet, report as rule hygiene |
| Yes | Yes | Not open | Any | Not exposed on that port |

## Load balancers

An internet-facing load balancer is reachable on its listener ports if its subnets route to an internet gateway and its group allows the traffic. The targets behind it are not directly reachable unless they also have their own public path.

## Databases

A database marked publicly accessible gets a public address only when it is in a public subnet. Check both the flag and the subnet route. A database that is not marked public cannot be reached from the internet even if its group is open.

## What to say when you cannot check

If a describe call is denied, say which check was skipped, and rate the finding as unconfirmed rather than reachable.
