import { getGroup, respondToGroupInvite, type GroupState } from "@/lib/api";
import { useToast } from "@pxlkit/ui-kit";
import { useEffect, useState } from "react";

export type GroupInvite = GroupState["invites"][number];

export function useGroupInvites() {
  const [invites, setInvites] = useState<GroupInvite[]>([]);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    getGroup()
      .then((data) => setInvites(data.invites))
      .catch(() => setError("Couldn't load group invites."));
  }, []);

  async function respond(inviteId: number, action: "accept" | "decline") {
    try {
      await respondToGroupInvite(inviteId, action);
      const name = invites.find((invite) => invite.id === inviteId)?.group.name;
      toast.success(action === "accept" ? `Joined ${name ?? "the group"}` : "Invite declined");
      // Joining a group cancels your other pending invites on the server.
      setInvites((previous) =>
        action === "accept" ? [] : previous.filter((invite) => invite.id !== inviteId),
      );
      setError(null);
    } catch (err) {
      // e.g. "Leave your current group before joining another."
      setError(
        err instanceof Error ? err.message : `Couldn't ${action} the invite. Please try again.`,
      );
    }
  }

  return {
    invites,
    acceptInvite: (id: number) => respond(id, "accept"),
    declineInvite: (id: number) => respond(id, "decline"),
    error,
  };
}
