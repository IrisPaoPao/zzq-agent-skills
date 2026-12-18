// ${taskTitle}
// 新增菜单-${menuName}
// ${author}

// 生成前替换全部占位符，禁止直接执行。示例含四套模板、三个功能项，每套一个角色，按实际范围增减。
// 按 SKILL.md 的“确认应用模板”核对具体模板。只给数量时先查候选再询问，范围未定不生成最终脚本。
// N 为确认的模板数，M 为功能项数。单模板只保留 i=1 的模板语句，功能项仍按需保留。
// 下标 i 表示应用模板，j 表示功能项，从 1 开始。相同占位符始终复用同一个值。
// 查询已有记录：parentFunctionId 是功能库父级。按 appId_i 分别查父菜单 parentPermissionId_i 和获授权角色 groupId_i。
// 新增时生成：functionId、functionProductId、functionItemId_j、applicationFunctionId_i、permissionId_i、
// permissionItemId_i_j（模板 i 的菜单与功能项 j 的关系主键）、groupPermissionId_i。每条新记录使用独立主键。
// 本例 auth_temp_permission_item.function_id 指向 functionItemId_j，按目标库实际关联键复核。
// 业务配置：menuName、menuCode、functionItemName_j、functionItemCode_j、productAttributionCode、applicableVersion。
// 核对后填写：全表分配的 functionCode、功能排序 functionDisplaySort、逐模板排序 permissionDisplaySort_i、审计人 operatorId 和时间 now。更新全局功能版本时填写已核实的 functionVersionId。
// 仅在确认替换范围后保留对应 DELETE。未明确随模板授权时移除角色段，版本更新按实际变更保留。

if(true){
    executeMultiCommand("""

        DELETE FROM auth_temp_function WHERE rec_id = '${functionId}';
        INSERT INTO auth_temp_function (rec_id, code, name, parent_id, enabled, url, internal, category, leaf, function_code, description, version, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted, applicable_version, config, display_sort, mobile_url, icon, all_check, icon_url, page_type) VALUES (${functionId}, '${menuCode}', '${menuName}', ${parentFunctionId}, true, '', false, false, true, '${functionCode}', null, null, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false, '${applicableVersion}', null, ${functionDisplaySort}, '', null, false, null, null);

        DELETE FROM auth_temp_function_item WHERE function_id=${functionId};
        INSERT INTO auth_temp_function_item (rec_id, code, name, function_id, internal, enabled, description, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted) VALUES (${functionItemId_1}, '${functionItemCode_1}', '${functionItemName_1}', ${functionId}, null, true, null, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false);
        INSERT INTO auth_temp_function_item (rec_id, code, name, function_id, internal, enabled, description, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted) VALUES (${functionItemId_2}, '${functionItemCode_2}', '${functionItemName_2}', ${functionId}, null, true, null, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false);
        INSERT INTO auth_temp_function_item (rec_id, code, name, function_id, internal, enabled, description, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted) VALUES (${functionItemId_3}, '${functionItemCode_3}', '${functionItemName_3}', ${functionId}, null, true, null, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false);

        DELETE FROM auth_temp_function_product WHERE function_id=${functionId};
        INSERT INTO auth_temp_function_product (rec_id, function_id, product_attribution_code, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${functionProductId}, ${functionId}, '${productAttributionCode}', '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);

        -- 每套目标模板 i 建立一条应用关联。
        DELETE FROM auth_temp_application_function WHERE function_id=${functionId} AND app_id=${appId_1};
        INSERT INTO auth_temp_application_function (rec_id, app_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${applicationFunctionId_1}, ${appId_1}, ${functionId}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_application_function WHERE function_id=${functionId} AND app_id=${appId_2};
        INSERT INTO auth_temp_application_function (rec_id, app_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${applicationFunctionId_2}, ${appId_2}, ${functionId}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_application_function WHERE function_id=${functionId} AND app_id=${appId_3};
        INSERT INTO auth_temp_application_function (rec_id, app_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${applicationFunctionId_3}, ${appId_3}, ${functionId}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_application_function WHERE function_id=${functionId} AND app_id=${appId_4};
        INSERT INTO auth_temp_application_function (rec_id, app_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${applicationFunctionId_4}, ${appId_4}, ${functionId}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);

        -- 按模板 i 独立核对父菜单与排序。
        DELETE FROM auth_temp_permission WHERE function_id=${functionId} AND app_id=${appId_1};
        INSERT INTO auth_temp_permission (rec_id, name, internal, parent_id, open_mode, display_sort, app_id, category, function_id, leaf, applied_range, enabled, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted, config, virtual_flag) VALUES (${permissionId_1}, '${menuName}', true, ${parentPermissionId_1}, 0, ${permissionDisplaySort_1}, ${appId_1}, false, ${functionId}, true, '0', true, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false, null, false);
        DELETE FROM auth_temp_permission WHERE function_id=${functionId} AND app_id=${appId_2};
        INSERT INTO auth_temp_permission (rec_id, name, internal, parent_id, open_mode, display_sort, app_id, category, function_id, leaf, applied_range, enabled, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted, config, virtual_flag) VALUES (${permissionId_2}, '${menuName}', true, ${parentPermissionId_2}, 0, ${permissionDisplaySort_2}, ${appId_2}, false, ${functionId}, true, '0', true, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false, null, false);
        DELETE FROM auth_temp_permission WHERE function_id=${functionId} AND app_id=${appId_3};
        INSERT INTO auth_temp_permission (rec_id, name, internal, parent_id, open_mode, display_sort, app_id, category, function_id, leaf, applied_range, enabled, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted, config, virtual_flag) VALUES (${permissionId_3}, '${menuName}', true, ${parentPermissionId_3}, 0, ${permissionDisplaySort_3}, ${appId_3}, false, ${functionId}, true, '0', true, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false, null, false);
        DELETE FROM auth_temp_permission WHERE function_id=${functionId} AND app_id=${appId_4};
        INSERT INTO auth_temp_permission (rec_id, name, internal, parent_id, open_mode, display_sort, app_id, category, function_id, leaf, applied_range, enabled, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version, deleted, config, virtual_flag) VALUES (${permissionId_4}, '${menuName}', true, ${parentPermissionId_4}, 0, ${permissionDisplaySort_4}, ${appId_4}, false, ${functionId}, true, '0', true, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1, false, null, false);

        -- 按模板 i 挂载所需功能项 j，全部挂载时共 N × M 条关联。
        DELETE FROM auth_temp_permission_item WHERE permission_id=${permissionId_1};
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_1_1}, ${permissionId_1}, ${functionItemId_1}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_1_2}, ${permissionId_1}, ${functionItemId_2}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_1_3}, ${permissionId_1}, ${functionItemId_3}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_permission_item WHERE permission_id=${permissionId_2};
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_2_1}, ${permissionId_2}, ${functionItemId_1}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_2_2}, ${permissionId_2}, ${functionItemId_2}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_2_3}, ${permissionId_2}, ${functionItemId_3}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_permission_item WHERE permission_id=${permissionId_3};
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_3_1}, ${permissionId_3}, ${functionItemId_1}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_3_2}, ${permissionId_3}, ${functionItemId_2}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_3_3}, ${permissionId_3}, ${functionItemId_3}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_permission_item WHERE permission_id=${permissionId_4};
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_4_1}, ${permissionId_4}, ${functionItemId_1}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_4_2}, ${permissionId_4}, ${functionItemId_2}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        INSERT INTO auth_temp_permission_item (rec_id, permission_id, function_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${permissionItemId_4_3}, ${permissionId_4}, ${functionItemId_3}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);

        -- 仅按模板 i 明确授权的角色生成，每个菜单与角色组合一条。
        DELETE FROM auth_temp_group_permission WHERE permission_id=${permissionId_1} AND group_id=${groupId_1};
        INSERT INTO auth_temp_group_permission (rec_id, group_id, permission_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${groupPermissionId_1}, ${groupId_1}, ${permissionId_1}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_group_permission WHERE permission_id=${permissionId_2} AND group_id=${groupId_2};
        INSERT INTO auth_temp_group_permission (rec_id, group_id, permission_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${groupPermissionId_2}, ${groupId_2}, ${permissionId_2}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_group_permission WHERE permission_id=${permissionId_3} AND group_id=${groupId_3};
        INSERT INTO auth_temp_group_permission (rec_id, group_id, permission_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${groupPermissionId_3}, ${groupId_3}, ${permissionId_3}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);
        DELETE FROM auth_temp_group_permission WHERE permission_id=${permissionId_4} AND group_id=${groupId_4};
        INSERT INTO auth_temp_group_permission (rec_id, group_id, permission_id, rec_created_by, rec_created_org, rec_created_time, rec_modified_by, rec_modified_org, rec_modified_time, rec_version) VALUES (${groupPermissionId_4}, ${groupId_4}, ${permissionId_4}, '${operatorId}', null, '${now}', '${operatorId}', null, '${now}', 1);

        -- 仅对实际受影响的应用模板各更新一次。
        UPDATE auth_temp_application SET template_version=template_version+0.01 WHERE rec_id=${appId_1};
        UPDATE auth_temp_application SET template_version=template_version+0.01 WHERE rec_id=${appId_2};
        UPDATE auth_temp_application SET template_version=template_version+0.01 WHERE rec_id=${appId_3};
        UPDATE auth_temp_application SET template_version=template_version+0.01 WHERE rec_id=${appId_4};
        UPDATE auth_temp_function_version SET template_version=template_version+0.01 WHERE rec_id=${functionVersionId};

    """)
}
