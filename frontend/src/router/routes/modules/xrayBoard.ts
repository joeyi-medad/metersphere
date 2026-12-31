import { DEFAULT_LAYOUT } from '../base';
import type { AppRouteRecordRaw } from '../types';

const XrayBoard: AppRouteRecordRaw = {
  path: '/xray-board',
  name: 'XrayBoard',
  redirect: '/xray-board/index',
  component: DEFAULT_LAYOUT,
  meta: {
    locale: 'menu.xrayBoard',
    collapsedLocale: 'menu.xrayBoardShort',
    icon: 'icon-a-icon_test-tracking_filled1',
    order: 3,
    hideChildrenInMenu: true,
    roles: ['*'],
  },
  children: [
    {
      path: 'index',
      name: 'XrayBoardIndex',
      component: () => import('@/views/xray-board/index.vue'),
      meta: {
        locale: 'menu.xrayBoard',
        roles: ['*'],
        isTopMenu: true,
      },
    },
  ],
};

export default XrayBoard;
