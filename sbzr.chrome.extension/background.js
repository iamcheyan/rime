// The background entry point runs on its own, without the shared page script.
const extensionApi = globalThis.browser ?? globalThis.chrome;
const menus = extensionApi.contextMenus ?? extensionApi.menus;
const ADD_TO_FIXED_DICT_MENU_ID = 'sbzr-add-to-fixed-dict';
const ADD_TO_FIXED_DICT_COMMAND = 'add-selection-to-fixed-dict';
const NOTEPAD_PAGE_URL = extensionApi.runtime.getURL('notepad/index.html');

async function createContextMenus() {
  if (!menus) return;
  try {
    await menus.removeAll();
    menus.create({
      id: ADD_TO_FIXED_DICT_MENU_ID,
      title: 'Add to Dictionary',
      contexts: ['selection']
    });
  } catch (error) {
    console.warn('Could not create the dictionary context menu.', error);
  }
}

extensionApi.runtime.onInstalled?.addListener(createContextMenus);
extensionApi.runtime.onStartup?.addListener(createContextMenus);

async function sendSelectionMessage(tab, message) {
  try {
    if (tab?.url?.startsWith(NOTEPAD_PAGE_URL)) {
      await extensionApi.runtime.sendMessage(message);
    } else if (Number.isInteger(tab?.id)) {
      await extensionApi.tabs.sendMessage(tab.id, message);
    }
  } catch {
    // Ignore pages where the receiver is unavailable.
  }
}

menus?.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== ADD_TO_FIXED_DICT_MENU_ID || !info.selectionText) return;
  void sendSelectionMessage(tab, {
    type: 'sbzr_add_selection_to_fixed_dict',
    text: info.selectionText
  });
});

extensionApi.commands?.onCommand?.addListener(async (command) => {
  if (command !== ADD_TO_FIXED_DICT_COMMAND) return;

  try {
    const [tab] = await extensionApi.tabs.query({ active: true, currentWindow: true });
    await sendSelectionMessage(tab, { type: 'sbzr_add_current_selection_to_fixed_dict' });
  } catch (error) {
    console.warn('Could not find the active tab for the dictionary shortcut.', error);
  }
});
