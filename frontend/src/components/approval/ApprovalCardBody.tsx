"use client";

import { useContext, useState } from "react";
import { useStateField, useTriggerAction } from "@openuidev/react-lang";
import { motion } from "motion/react";
import { ChevronDown, Pencil } from "lucide-react";

import {
  ApprovalOptionRow,
  ClampedText,
  describeOtherClients,
  EASE_OUT,
  OptionSource,
  type CardOption,
} from "@/components/approval/ApprovalOptionRow";
import { SelectedHighlight } from "@/components/approval/SelectedHighlight";
import { SubmittingContext } from "@/components/approval/SubmittingContext";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  CUSTOM_OPTION_ID,
  FIELD_ANSWER_TEXT,
  FIELD_CLIENT_SPECIFIC,
  FIELD_SELECTED_OPTION,
} from "@/lib/approval-card-spec";
import { getCategoryLabel } from "@/lib/labels";

export interface ApprovalCardBodyProps {
  questionId: string;
  questionNumber: string;
  questionText: string;
  flagReason: string;
  category: string;
  options: CardOption[];
  referenceOnly: CardOption[];
  defaultOptionId: string;
  // These come from the parsed OpenUI spec and must be handed back to triggerAction unchanged.
  approveAction: unknown;
  editAction: unknown;
  rejectAction: unknown;
}

// The visible approval card. It runs inside the OpenUI Renderer, so the OpenUI hooks work here.
export function ApprovalCardBody(props: ApprovalCardBodyProps) {
  const triggerAction = useTriggerAction();
  const isSubmitting = useContext(SubmittingContext);

  // An option that names another client cannot be approved as it is, so it opens ready to edit.
  const defaultOption = props.options.find((option) => option.optionId === props.defaultOptionId);
  const defaultNeedsEdit = defaultOption !== undefined && defaultOption.otherClientNames.length > 0;

  // The card's choices live in OpenUI's form state (useStateField, as the OpenUI docs show),
  // so the Renderer hands them to onAction in event.formState when a button is pressed.
  const selectedOptionField = useStateField(FIELD_SELECTED_OPTION, props.defaultOptionId);
  // The text in the textarea: the user's own answer, or an edited copy of an option.
  const answerTextField = useStateField(FIELD_ANSWER_TEXT, defaultNeedsEdit ? defaultOption.text : "");
  const clientSpecificField = useStateField(FIELD_CLIENT_SPECIFIC, false);
  // True after the user clicked "Edit this text" on a real option. Only the screen needs it.
  const [isEditingOption, setIsEditingOption] = useState(defaultNeedsEdit);

  const selectedOptionId = selectedOptionField.value;
  const answerText = answerTextField.value;

  const isWriteMyOwn = selectedOptionId === CUSTOM_OPTION_ID;
  const selectedOption = props.options.find((option) => option.optionId === selectedOptionId);
  const showTextarea = isWriteMyOwn || isEditingOption;

  const hasChangedOptionText = selectedOption !== undefined && isEditingOption && answerText !== selectedOption.text;
  const hasOwnText = isWriteMyOwn && answerText.trim() !== "";
  const otherClientWarning = selectedOption !== undefined ? describeOtherClients(selectedOption) : "";
  // One Approve button: it saves the typed text when there is some, otherwise the chosen option as it is.
  const usesTypedText = hasOwnText || hasChangedOptionText;
  let canApprove = false;
  if (usesTypedText) {
    canApprove = answerText.trim() !== "" && !isSubmitting;
  } else {
    canApprove = !isWriteMyOwn && otherClientWarning === "" && !isSubmitting;
  }

  function handleApprove() {
    if (usesTypedText) {
      runAction("Approve", props.editAction);
    } else {
      runAction("Approve", props.approveAction);
    }
  }

  function handleSelectOption(newOptionId: string) {
    // Clicking the option that is already selected must not throw away the text being edited.
    if (newOptionId === selectedOptionId) {
      return;
    }
    selectedOptionField.setValue(newOptionId);
    // Each choice starts fresh: no leftover text from another option.
    answerTextField.setValue("");
    setIsEditingOption(false);
    // An option that names another client goes straight to editing, so the name can be deleted.
    const newOption = props.options.find((option) => option.optionId === newOptionId);
    if (newOption !== undefined && newOption.otherClientNames.length > 0) {
      answerTextField.setValue(newOption.text);
      setIsEditingOption(true);
    }
  }

  function handleStartEditing() {
    if (selectedOption !== undefined) {
      answerTextField.setValue(selectedOption.text);
      setIsEditingOption(true);
    }
  }

  // The gotcha: pass the action object parsed from the spec (props.approveAction), never a hand-built one.
  // The cast is needed because OpenUI types the action as a union of several shapes.
  function runAction(label: string, parsedAction: unknown) {
    triggerAction(label, undefined, parsedAction as Parameters<typeof triggerAction>[2]);
  }

  return (
    <Card className="gap-0 rounded-[14px] py-0 shadow-card [--card-spacing:--spacing(5)]">
      <CardHeader className="gap-3 pt-5">
        <div className="flex flex-wrap items-center gap-1.5">
          {props.questionNumber !== "" ? <Badge variant="outline" className="font-mono">Q {props.questionNumber}</Badge> : null}
          {props.flagReason !== "" ? (
            <Badge className="border-amber-500/20 bg-amber-500/[0.08] text-amber-800 dark:border-amber-400/20 dark:bg-amber-400/[0.10] dark:text-amber-300">
              {props.flagReason}
            </Badge>
          ) : null}
          <Badge variant="outline">{getCategoryLabel(props.category)}</Badge>
        </div>
        <CardTitle className="font-sans text-base leading-snug font-medium">{props.questionText}</CardTitle>
      </CardHeader>

      <CardContent className="space-y-4 pt-4 pb-5">
        <RadioGroup
          value={selectedOptionId}
          onValueChange={(value) => handleSelectOption(String(value))}
          className="gap-2.5"
          aria-label="Answer options"
        >
          {props.options.map((option, index) => (
            <ApprovalOptionRow
              key={option.optionId}
              option={option}
              isSelected={option.optionId === selectedOptionId}
              questionId={props.questionId}
              index={index}
              onSelect={handleSelectOption}
            />
          ))}

          {/* "Write my own" is always the last choice. */}
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{
              opacity: 1,
              y: 0,
              transition: { duration: 0.4, ease: EASE_OUT, delay: 0.06 + props.options.length * 0.05 },
            }}
            onClick={() => handleSelectOption(CUSTOM_OPTION_ID)}
            className={`relative flex cursor-pointer items-center gap-3 rounded-[10px] border p-3.5 transition-colors duration-150 ${
              isWriteMyOwn ? "border-primary/50" : "border-dashed hover:border-foreground/20 hover:bg-accent/40"
            }`}
          >
            {isWriteMyOwn ? <SelectedHighlight questionId={props.questionId} /> : null}
            <RadioGroupItem value={CUSTOM_OPTION_ID} id={`custom-${props.questionId}`} className="relative" />
            <Label htmlFor={`custom-${props.questionId}`} className="relative flex-1 cursor-pointer text-sm">
              <Pencil className="size-3.5 text-muted-foreground" />
              Write my own
            </Label>
          </motion.div>
        </RadioGroup>

        {props.options.length === 0 ? (
          <p className="text-xs text-muted-foreground">No approved answer can be suggested here. Please write one.</p>
        ) : null}

        {selectedOption !== undefined && !isEditingOption ? (
          <Button type="button" variant="ghost" onClick={handleStartEditing}>
            <Pencil />
            Edit this text
          </Button>
        ) : null}

        {showTextarea ? (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.32, ease: EASE_OUT }}>
            <Textarea
              value={answerText}
              onChange={(event) => answerTextField.setValue(event.target.value)}
              rows={6}
              placeholder="Type the answer to send to the client"
              aria-label="Your answer"
              className="rounded-[10px] bg-background text-[15px] leading-relaxed"
            />
          </motion.div>
        ) : null}

        {props.referenceOnly.length > 0 ? (
          <Collapsible>
            <CollapsibleTrigger className="group flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground">
              <ChevronDown className="size-3 transition-transform group-data-panel-open:rotate-180" />
              References only (not selectable) · {props.referenceOnly.length}
            </CollapsibleTrigger>
            <CollapsibleContent className="mt-2 space-y-2">
              {props.referenceOnly.map((reference) => (
                <div key={reference.refId} className="space-y-2 rounded-[10px] border border-dashed bg-muted/40 p-3">
                  <ClampedText text={reference.text} />
                  <OptionSource option={reference} />
                </div>
              ))}
            </CollapsibleContent>
          </Collapsible>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          <div className="flex items-center gap-2">
            <Checkbox
              id={`client-specific-${props.questionId}`}
              checked={clientSpecificField.value}
              onCheckedChange={(checked) => clientSpecificField.setValue(checked === true)}
            />
            <Label htmlFor={`client-specific-${props.questionId}`} className="text-sm font-normal">
              Client-specific answer
            </Label>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="ghost"
              disabled={isSubmitting}
              onClick={() => runAction("Reject", props.rejectAction)}
            >
              Reject
            </Button>
            {/* A disabled button gets no hover events, so the tooltip sits on a wrapper. */}
            <Tooltip>
              <TooltipTrigger render={<span tabIndex={otherClientWarning !== "" && !usesTypedText ? 0 : -1} />}>
                <Button type="button" disabled={!canApprove} onClick={handleApprove}>
                  Approve
                </Button>
              </TooltipTrigger>
              {otherClientWarning !== "" ? <TooltipContent>{otherClientWarning}</TooltipContent> : null}
            </Tooltip>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
