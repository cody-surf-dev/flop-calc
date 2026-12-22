#!/usr/bin/env python3
"""Adds per-combo action EVs to TexasSolver console dumps ("evs" next to "strategy"). Port of the GUI branch code."""
import sys, re
S = sys.argv[1]
def sub(p, a, b, n=1):
    s = open(S + p).read()
    assert a in s, (p, a[:60]); s = s.replace(a, b, n); open(S + p, "w").write(s)
sub("/include/trainable/Trainable.h", "    virtual TrainableType get_type() = 0;",
    "    virtual TrainableType get_type() = 0;\n    virtual void setEv(const vector<float>& evs) {}\n    virtual json dump_evs() { return json(); }")
sub("/include/trainable/DiscountedCfrTrainable.h", "    vector<float> cum_r_plus;", "    vector<float> cum_r_plus;\n    vector<float> evs;")
sub("/include/trainable/DiscountedCfrTrainable.h", "    json dump_strategy(bool with_state) override;",
    "    json dump_strategy(bool with_state) override;\n    void setEv(const vector<float>& evs) override;\n    json dump_evs() override;")
sub("/src/trainable/DiscountedCfrTrainable.cpp", "json DiscountedCfrTrainable::dump_strategy(bool with_state) {", r'''void DiscountedCfrTrainable::setEv(const vector<float>& e) {
    if (this->evs.size() != e.size()) this->evs = vector<float>(e.size(), 0.0);
    for (std::size_t i = 0; i < e.size(); i++) if (e[i] == e[i]) this->evs[i] = e[i];
}
json DiscountedCfrTrainable::dump_evs() {
    json ev;
    if (this->evs.empty()) return ev;
    for (int i = 0; i < this->privateCards->size(); i++) {
        vector<float> one(this->action_number);
        for (int j = 0; j < this->action_number; j++) one[j] = this->evs[j * this->privateCards->size() + i];
        ev[fmt::format("{}", (*this->privateCards)[i].toString())] = one;
    }
    return ev;
}
json DiscountedCfrTrainable::dump_strategy(bool with_state) {''')
sub("/src/solver/PCfrSolver.cpp", "        if(!this->distributing_task) {\n            if (iter > this->warmup) {", r'''        if (iter % this->print_interval == 0) {
            float oppo_sum = 0;
            vector<float> oppo_card_sum(52, 0.0f);
            const vector<PrivateCards>& oppo_hand = playerHands(oppo);
            for (std::size_t i = 0; i < oppo_hand.size(); i++) {
                oppo_card_sum[oppo_hand[i].card1] += reach_probs[i];
                oppo_card_sum[oppo_hand[i].card2] += reach_probs[i];
                oppo_sum += reach_probs[i];
            }
            const vector<PrivateCards>& player_hand = playerHands(player);
            vector<float> evs(actions.size() * node_player_private_cards.size(), 0.0f);
            for (std::size_t action_id = 0; action_id < actions.size(); action_id++) {
                if (all_action_utility[action_id].empty()) continue;
                for (std::size_t hand_id = 0; hand_id < node_player_private_cards.size(); hand_id++) {
                    int same = this->pcm.indPlayer2Player(player, oppo, hand_id);
                    float plus = same == -1 ? 0 : reach_probs[same];
                    const PrivateCards& h = player_hand[hand_id];
                    float rp = oppo_sum - oppo_card_sum[h.card1] - oppo_card_sum[h.card2] + plus;
                    evs[hand_id + action_id * node_player_private_cards.size()] = all_action_utility[action_id][hand_id] / rp;
                }
            }
            trainable->setEv(evs);
        }
        if(!this->distributing_task) {
            if (iter > this->warmup) {''')
sub("/src/solver/PCfrSolver.cpp", '''            PCfrSolver::filterColliding((*retval)["strategy"],current_board_long);
        }''', '''            PCfrSolver::filterColliding((*retval)["strategy"],current_board_long);
            json ev = trainable->dump_evs();
            if (!ev.empty()) {
                for(vector<int> one_exchange:exchange_color_list) this->exchangeRange(ev,one_exchange[0],one_exchange[1],one_node);
                json tmp; tmp["strategy"] = ev; tmp["actions"] = (*retval)["strategy"]["actions"];
                PCfrSolver::filterColliding(tmp,current_board_long);
                (*retval)["evs"] = tmp["strategy"];
            }
        }''')
print("patched")
