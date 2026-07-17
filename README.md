# sybil-adaptation-analysis

Many attacks on the Tor network rely on injecting and controlling a large
number of nodes in order to perform traffic correlation and deanonymization
attacks. This also applies to more niche and advanced attacks, whose
underlying methodology similarly depends on the presence of malicious nodes
in the network.
Given that Sybil attacks are a critical component of many threats, im-
proving their detection is essential. Tor already provides a Sybil detection
tool, Sybilhunter. However, some threat actors have demonstrated to
have successfully deployed Sybils, particularly considering how adversarial
strategies and the broader networking landscape have evolved since 2016.
The case of KAX17 demonstrates this limitation, as the attacker was
able to control a significant portion of the network.
