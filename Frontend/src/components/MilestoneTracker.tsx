import { CheckCircle, Circle } from 'lucide-react';
import { ScrollArea } from './ui/scroll-area';
import type { Milestone } from '@/services/api';

export const MilestoneTracker = ({ milestones }: { milestones: Milestone[] }) => {
  const reached = milestones.filter((m) => m.achievedDay !== null);
  const remaining = milestones.filter((m) => m.achievedDay === null);

  return (
    <ScrollArea className="h-[300px] pr-4">
      <div className="space-y-3">
        {[...reached, ...remaining].map((milestone) => (
          <div key={milestone.id} className="p-3 rounded-lg border border-white/10 bg-white/5 flex items-start gap-3">
            {milestone.achievedDay !== null ? (
              <CheckCircle className="h-4 w-4 mt-1 shrink-0 text-green-400" />
            ) : (
              <Circle className="h-4 w-4 mt-1 shrink-0 text-gray-400" />
            )}
            <div className="min-w-0">
              <h4 className="font-medium text-white">{milestone.title}</h4>
              <div className="text-xs text-slate-400">
                {milestone.phase}
                {milestone.achievedDay !== null && ` · reached on day ${milestone.achievedDay}`}
              </div>
              {milestone.description && <p className="text-sm text-blue-200 mt-1">{milestone.description}</p>}
            </div>
          </div>
        ))}
      </div>
    </ScrollArea>
  );
};
