import backend.app.llm_ollama as ll

class P:
    def __init__(self, msg):
        self.tenant_message = msg
        self.tenant_id = None
        self.tenant_name = None
        self.property_id = 'p-test'
        self.unit = '1'
        self.geolocation = {'lat': 0.0, 'lng': 0.0}

# Case: model says 'other' but message describes a broken light bulb
text = '{"category": "other", "priority": "low", "confidence": 0.5, "short_reply_to_tenant": "ok", "recommended_action": {"action_type": "escalate_to_manager"}, "need_vendor_search": false}'
payload = P('The light bulb in the hallway is broken and flickering')
triage = ll.OllamaClient()._parse_and_build(text, payload)
print('Broken bulb message ->', triage.category)

# Case: dogs barking
text2 = '{"category": "pest", "priority": "low", "confidence": 0.9, "short_reply_to_tenant": "We heard that too.", "recommended_action": {"action_type": "escalate_to_manager"}, "need_vendor_search": false}'
payload2 = P('Dogs barking loudly all night next door')
triage2 = ll.OllamaClient()._parse_and_build(text2, payload2)
print('Dogs barking message ->', triage2.category)
