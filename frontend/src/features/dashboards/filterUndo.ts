export type FilterUndoSnapshot<T>={boardId:string;guardKey:string;value:T};

function clone<T>(value:T):T{
  if(typeof structuredClone==='function')return structuredClone(value);
  return JSON.parse(JSON.stringify(value)) as T;
}

export function createFilterUndoSnapshot<T>(boardId:string,guardKey:string,value:T):FilterUndoSnapshot<T>{
  return {boardId,guardKey,value:clone(value)};
}

export function canRestoreFilterUndoSnapshot<T>(snapshot:FilterUndoSnapshot<T>|null,boardId:string,guardKey:string):boolean{
  return !!snapshot&&snapshot.boardId===boardId&&snapshot.guardKey===guardKey;
}

export function restoreFilterUndoSnapshot<T>(snapshot:FilterUndoSnapshot<T>|null,boardId:string,guardKey:string):T|null{
  if(!canRestoreFilterUndoSnapshot(snapshot,boardId,guardKey)||!snapshot)return null;
  return clone(snapshot.value);
}
