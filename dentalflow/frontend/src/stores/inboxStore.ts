import { create } from "zustand";
import type {
  ConversationResponse,
  MessageResponse,
  ClientResponse,
} from "@/lib/api";

interface InboxState {
  conversations: ConversationResponse[];
  selectedConversation: ConversationResponse | null;
  messages: MessageResponse[];
  clientCard: ClientResponse | null;
  wsConnected: boolean;
  setConversations: (list: ConversationResponse[]) => void;
  setSelectedConversation: (c: ConversationResponse | null) => void;
  setMessages: (list: MessageResponse[]) => void;
  appendMessage: (m: MessageResponse) => void;
  setClientCard: (client: ClientResponse | null) => void;
  setWsConnected: (v: boolean) => void;
  addOrUpdateConversation: (c: ConversationResponse) => void;
  reset: () => void;
}

const initialState = {
  conversations: [],
  selectedConversation: null,
  messages: [],
  clientCard: null,
  wsConnected: false,
};

export const useInboxStore = create<InboxState>((set) => ({
  ...initialState,
  setConversations: (list) => set({ conversations: list }),
  setSelectedConversation: (c) =>
    set({ selectedConversation: c, messages: [], clientCard: null }),
  setMessages: (list) => set({ messages: list }),
  appendMessage: (m) =>
    set((s) => ({ messages: [...s.messages, m] })),
  setClientCard: (client) => set({ clientCard: client }),
  setWsConnected: (v) => set({ wsConnected: v }),
  addOrUpdateConversation: (c) =>
    set((s) => {
      const idx = s.conversations.findIndex((x) => x.id === c.id);
      const next =
        idx >= 0
          ? s.conversations.map((x, i) => (i === idx ? c : x))
          : [c, ...s.conversations];
      return { conversations: next };
    }),
  reset: () => set(initialState),
}));
