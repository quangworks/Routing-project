####################################################
# LSrouter.py
# Name:Phan Huy Quang
# HUID:24022827
#####################################################

from router import Router
from packet import Packet
import json
import heapq

class LSrouter(Router):
    """Link state routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        
        # Link state database: node -> (seq_num, {neighbor: cost})
        self.lsdb = {}

        # Neighbors trực tiếp: port -> (neighbor_addr, cost)
        self.neighbors = {}

        # Forwarding table: dest -> port
        self.forwarding_table = {}

        # Sequence number của chính mình
        self.seq_num = 0

        # Init chính mình
        self.lsdb[self.addr] = (self.seq_num, {})

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            if packet.dst_addr in self.forwarding_table:
                self.send(self.forwarding_table[packet.dst_addr], packet)
        else:
            try:
                data = json.loads(packet.content)
            except (json.JSONDecodeError, TypeError, ValueError, KeyError):
                return

            src = data["src"]
            seq = data["seq"]
            links = data["links"]

            # Nếu mới hơn → update
            if src not in self.lsdb or seq > self.lsdb[src][0]:
                self.lsdb[src] = (seq, links)

                # Recompute routes
                self.run_dijkstra()

                # Flood tiếp (trừ port nhận)
                for p in self.neighbors:
                    if p != port:
                        self.send(p, packet)

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbors[port] = (endpoint, cost)

        self.update_own_lsa()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbors:
            del self.neighbors[port]

        self.update_own_lsa()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.update_own_lsa()

    def update_own_lsa(self):
        # Tăng sequence
        self.seq_num += 1

        links = {}
        for port in self.neighbors:
            neighbor, cost = self.neighbors[port]
            links[neighbor] = cost

        self.lsdb[self.addr] = (self.seq_num, links)

        # Recompute routes
        self.run_dijkstra()

        # Broadcast
        packet = self.create_lsa_packet()
        for port in self.neighbors:
            self.send(port, packet)

    def create_lsa_packet(self):
        data = {
            "src": self.addr,
            "seq": self.seq_num,
            "links": self.lsdb[self.addr][1]
        }
        return Packet(
            kind=Packet.ROUTING,
            src_addr=self.addr,
            dst_addr=None,
            content=json.dumps(data)
        )
    
    def run_dijkstra(self):
        dist = {self.addr: 0}
        prev = {}
        pq = [(0, self.addr)]

        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]:
                continue

            if u not in self.lsdb:
                continue

            _, neighbors = self.lsdb[u]

            for v in neighbors:
                cost = neighbors[v]
                nd = d + cost

                if v not in dist or nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))

        # Build forwarding table
        self.forwarding_table = {}

        for dest in dist:
            if dest == self.addr:
                continue

            cur = dest
            while prev.get(cur) != self.addr:
                cur = prev.get(cur)
                if cur is None:
                    break

            # tìm port
            for port in self.neighbors:
                neighbor, _ = self.neighbors[port]
                if neighbor == cur:
                    self.forwarding_table[dest] = port
                    break
        
    def __repr__(self):     
        """Representation for debugging in the network visualizer."""
        # TODO
        #   NOTE This method is for your own convenience and will not be graded
        return f"LSrouter({self.addr}, FT={self.forwarding_table})"
