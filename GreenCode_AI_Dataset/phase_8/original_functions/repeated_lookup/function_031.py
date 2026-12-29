import ipaddress

def function_031(addresses, routes):
    """Select the longest matching IP route prefix for each address."""
    out = []
    for address in addresses:
        parsed = ipaddress.ip_address(address)
        best, best_prefix = None, -1
        for network, payload in routes:
            net = ipaddress.ip_network(network, strict=False)
            if parsed in net and net.prefixlen > best_prefix:
                best, best_prefix = payload, net.prefixlen
        out.append(best)
    return out
