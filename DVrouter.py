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
        
        # Tất cả các destination này router biết được, cùng chi phí để đến
        self.dv = {self.addr: 0}
        
        # Cái port nào để forward packets tới destination
        self.forwarding_table = {}
        
        # Chi phí trực tiếp qua từng port (cách xa hàng xóm)
        self.neighbor_cost = {}
        
        # Lưu địa chỉ của hàng xóm (cần cho split horizon)
        self.neighbor_addr = {}
        
        # Infinity value để xử lý count-to-infinity problem
        self.INFINITY = 16

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            # Đây là data packet từ client
            # Kiểm tra có biết đường tới destination không
            if packet.dst_addr in self.forwarding_table:
                out_port = self.forwarding_table[packet.dst_addr]
                self.send(out_port, packet)
        else:
            # Đây là routing packet (distance vector) từ neighbor
            # Parse DV từ neighbor (packet.content là JSON string)
            try:
                neighbor_dv = json.loads(packet.content)
            except (json.JSONDecodeError, TypeError, ValueError):
                # Packet không hợp lệ, bỏ qua
                return
            
            if port not in self.neighbor_cost:
                # Port này không phải neighbor hợp lệ
                return
            
            updated = False
            cost_to_neighbor = self.neighbor_cost[port]
            
            # Bellman-Ford update: distance[dest] = min(distance[dest], 
            # cost_to_neighbor + neighbor_dv[dest])
            for dest in neighbor_dv:
                if dest == self.addr:
                    # Bỏ qua route tới chính mình từ neighbor
                    continue
                
                neighbor_cost_to_dest = neighbor_dv[dest]
                
                # Nếu neighbor biết đường, tính chi phí qua neighbor
                if neighbor_cost_to_dest == self.INFINITY:
                    new_cost = self.INFINITY
                else:
                    new_cost = cost_to_neighbor + neighbor_cost_to_dest
                
                # Cap giá trị tại INFINITY
                if new_cost > self.INFINITY:
                    new_cost = self.INFINITY
                
                # Cập nhật nếu:
                # 1. Chưa biết route tới destination
                # 2. Tìm được route tốt hơn (new_cost < hiện tại)
                # 3. Route hiện tại qua port này mà thay đổi (xấu đi hoặc INFINITY)
                should_update = False
                
                if dest not in self.dv:
                    # Case 1: Chưa biết route
                    should_update = True
                elif new_cost < self.dv[dest]:
                    # Case 2: Tốt hơn
                    should_update = True
                elif dest in self.forwarding_table and self.forwarding_table[dest] == port:
                    # Case 3: Route hiện tại qua port này, cập nhật dù xấu đi
                    # (link bị suy yếu hoặc neighbor gửi INFINITY = link mất)
                    should_update = True
                
                if should_update:
                    self.dv[dest] = new_cost
                    if new_cost < self.INFINITY:
                        self.forwarding_table[dest] = port
                    else:
                        # Nếu cost = infinity, xóa khỏi FT
                        if dest in self.forwarding_table:
                            del self.forwarding_table[dest]
                    updated = True
            
            # Nếu có cập nhật → broadcast DV mới cho hàng xóm
            if updated:
                self.broadcast()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        # Lưu thông tin về neighbor mới
        self.neighbor_cost[port] = cost
        self.neighbor_addr[port] = endpoint
        
        # Có đường trực tiếp tới endpoint
        self.dv[endpoint] = cost
        self.forwarding_table[endpoint] = port
        
        # Broadcast DV mới cho tất cả hàng xóm
        self.broadcast()

    def handle_remove_link(self, port):
        """Handle removed link."""
        # Xóa neighbor
        if port in self.neighbor_cost:
            del self.neighbor_cost[port]
        if port in self.neighbor_addr:
            del self.neighbor_addr[port]
        
        # Tìm tất cả routes qua port này và set cost = infinity
        # Để trigger recalculation qua neighbors khác
        to_update = []
        for dest in list(self.forwarding_table):
            if self.forwarding_table[dest] == port:
                to_update.append(dest)
        
        # Set routes qua port bị xóa thành infinity
        updated = False
        for dest in to_update:
            if self.dv.get(dest, self.INFINITY) < self.INFINITY:
                self.dv[dest] = self.INFINITY
                del self.forwarding_table[dest]
                updated = True
        
        # Broadcast DV mới (với routes = infinity)
        if updated or to_update:  # Broadcast even if we removed routes
            self.broadcast()

    def handle_time(self, time_ms):
        """Handle current time."""
        # Broadcast DV định kỳ (heartbeat)
        # Điều này giúp propagate routing changes qua toàn mạng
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
            # Tạo DV để gửi cho neighbor qua port này
            # Áp dụng split horizon: nếu route qua port này, gửi infinity
            dv_to_send = {}
            
            for dest in self.dv:
                if dest == self.addr:
                    # Luôn gửi distance tới chính mình = 0
                    dv_to_send[dest] = 0
                elif dest in self.forwarding_table and self.forwarding_table[dest] == port:
                    # Split horizon with poisoned reverse:
                    # Nếu route qua port này, gửi infinity để tránh loop
                    dv_to_send[dest] = self.INFINITY
                else:
                    # Gửi distance bình thường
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

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter({self.addr}): DV={self.dv}, FT={self.forwarding_table}"
