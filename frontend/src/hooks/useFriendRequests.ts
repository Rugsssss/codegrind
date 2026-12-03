import { getFriendRequests, respondToFriendRequest, type FriendRequest } from "@/lib/api";
import { useToast } from "@pxlkit/ui-kit";
import { useEffect, useState } from "react";

export function useFriendRequests() {
  const [incomingRequests, setIncomingRequests] = useState<FriendRequest[]>([]);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    getFriendRequests()
      .then((data) => setIncomingRequests(data.incoming))
      .catch(() => setError("Couldn't load friend requests."));
  }, []);

  async function respond(requestId: number, action: "accept" | "reject") {
    try {
      await respondToFriendRequest(requestId, action);
      const sender = incomingRequests.find((r) => r.id === requestId)?.sender_username;
      toast.success(action === "accept" ? `You're now friends with ${sender ?? "them"}` : "Request declined");
      setIncomingRequests((previous) => previous.filter((r) => r.id !== requestId));
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : `Couldn't ${action} the request. Please try again.`,
      );
    }
  }

  return {
    incomingRequests,
    acceptRequest: (id: number) => respond(id, "accept"),
    rejectRequest: (id: number) => respond(id, "reject"),
    error,
  };
}
