import {createContext,type RefObject} from 'react';

export const PreparationChatHost=createContext<{
  shell:RefObject<HTMLDivElement|null>;
  visible:boolean;
  open:()=>void;
  close:()=>void;
}|null>(null);
