####################################################
# DVrouter.py
# Name:Phan Huy Quang
# HUID:24022827
#####################################################

from router import Router
from packet import Packet
import json


class DVrouter(Router):
    """Distance vector routing protocol implementation.

    Add your own class fields and initialization code (e.g. to create forwarding table
    data structures). See the `Router` base class for docstrings of the methods to
    override.
    """

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        
        self.dv = {self.addr: 0}
        self.forwarding_table = {}
        self.neighbor_cost = {}
        self.neighbor_addr = {}
        self.neighbor_dvs = {}

        self.INFINITY = 16

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            if packet.dst_addr in self.forwarding_table:
                self.send(self.forwarding_table[packet.dst_addr], packet)
        else:
            try:
                neighbor_dv = json.loads(packet.content)
            except (json.JSONDecodeError, TypeError, ValueError):
                return
            
            if port not in self.neighbor_cost:
                return
            
            self.neighbor_dvs[port] = neighbor_dv
            self.recompute_routes()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbor_cost[port] = cost
        self.neighbor_addr[port] = endpoint
        
        if port not in self.neighbor_dvs:
            self.neighbor_dvs[port] = {}
            
        self.recompute_routes()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbor_cost:
            del self.neighbor_cost[port]
        if port in self.neighbor_addr:
            del self.neighbor_addr[port]
        if port in self.neighbor_dvs:
            del self.neighbor_dvs[port]
            
        self.recompute_routes()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.broadcast()

    def broadcast(self):
        """Broadcast distance vector to all neighbors.
        
        Implement Split Horizon with Poisoned Reverse:
        - Nếu route tới destination D qua port P, khi send DV cho port P,
          set distance tới D = INFINITY để tránh count-to-infinity
        """
        for port in self.neighbor_cost:
            dv_to_send = {}
            
            for dest in self.dv:
                if dest == self.addr:
                    dv_to_send[dest] = 0
                elif dest in self.forwarding_table and self.forwarding_table[dest] == port:
                    dv_to_send[dest] = self.INFINITY
                else:
                    dv_to_send[dest] = self.dv[dest]
            
            # Gửi packet
            dv_content = json.dumps(dv_to_send)
            packet = Packet(
                kind=Packet.ROUTING,
                src_addr=self.addr,
                dst_addr=None,  # Broadcast
                content=dv_content
            )
            self.send(port, packet)

    def recompute_routes(self):
        """Tính toán lại toàn bộ bảng định tuyến dựa trên neighbor_dvs và neighbor_cost."""
        new_dv = {self.addr: 0}
        new_ft = {}
        
        # 1. Thu thập tất cả các destination
        all_destinations = set()
        for endpoint in self.neighbor_addr.values():
            all_destinations.add(endpoint)
        for ndv in self.neighbor_dvs.values():
            all_destinations.update(ndv.keys())
            
        if self.addr in all_destinations:
            all_destinations.remove(self.addr)
            
        # 2. Tìm đường đi ngắn nhất cho từng destination
        for dest in all_destinations:
            best_cost = self.INFINITY
            best_port = None
            
            for port, cost_to_neighbor in self.neighbor_cost.items():
                if port in self.neighbor_addr and self.neighbor_addr[port] == dest:
                    dist = 0
                else:
                    dist = self.neighbor_dvs.get(port, {}).get(dest, self.INFINITY)
                
                if dist == self.INFINITY:
                    total_cost = self.INFINITY
                else:
                    total_cost = min(self.INFINITY, cost_to_neighbor + dist)
                
                if total_cost < best_cost or (total_cost == best_cost and port == self.forwarding_table.get(dest)):
                    best_cost = total_cost
                    best_port = port
            
            if best_cost < self.INFINITY:
                new_dv[dest] = best_cost
                new_ft[dest] = best_port
                
        # 3. Nếu có thay đổi, lưu lại và broadcast
        if new_dv != self.dv or new_ft != self.forwarding_table:
            self.dv = new_dv
            self.forwarding_table = new_ft
            self.broadcast()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter({self.addr}): DV={self.dv}, FT={self.forwarding_table}"
