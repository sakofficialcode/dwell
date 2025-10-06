from importlib import util
import sys
spec = util.spec_from_file_location('llm_ollama', r'backend/app/llm_ollama.py')
ll = util.module_from_spec(spec)
spec.loader.exec_module(ll)

# Create a dummy payload object
class P:
    def __init__(self, msg):
        self.tenant_message = msg
        self.tenant_id = None
        self.tenant_name = None
        self.property_id = 'p-test'
        self.unit = '1'
        self.geolocation = {'lat': 0.0, 'lng': 0.0}

# Case 1: dogs barking
text = '{"category": "pest", "priority": "low", "confidence": 0.9, "short_reply_to_tenant": "We heard that too.", "recommended_action": {"action_type": "escalate_to_manager"}, "need_vendor_search": false}'
payload = P('Dogs barking loudly all night next door')
triage = ll.OllamaClient()._parse_and_build(text, payload)
print('Case dogs barking ->', triage.category)

# Case 2: broken lightbulb
text2 = '{"category": "general_repair", "priority": "low", "confidence": 0.8, "short_reply_to_tenant": "Thanks.", "recommended_action": {"action_type": "schedule_technician"}, "need_vendor_search": true}'
payload2 = P('The light bulb in the hallway is broken and flickering')
triage2 = ll.OllamaClient()._parse_and_build(text2, payload2)
print('Case broken lightbulb ->', triage2.category)

# Case 3: unrelated, ensure no override
text3 = '{"category": "plumbing", "priority": "high", "confidence": 0.95, "short_reply_to_tenant": "Turn off water.", "recommended_action": {"action_type": "call_plumber"}, "need_vendor_search": true}'
payload3 = P('Leak under sink')
triage3 = ll.OllamaClient()._parse_and_build(text3, payload3)
print('Case plumbing ->', triage3.category)
