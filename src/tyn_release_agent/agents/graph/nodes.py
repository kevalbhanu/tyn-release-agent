"""Registry of node names -> factories (implementations live in agents/nodes/)."""
from ..nodes.investigate import make_agent_node
from ..nodes.run_tools import make_tools_node

NODES = {"agent": make_agent_node, "tools": make_tools_node}
