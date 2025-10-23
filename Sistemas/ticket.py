import discord
from discord.ext import commands
import yaml
import random
import datetime
import asyncio
import re
import html
import os
import io

class TicketDropdown(discord.ui.Select):
    _config_cache = None
    _cache_time = None
    
    def __init__(self, config=None):
        self.config = config
        
        if not self.config:
            self.config = self._load_config_from_file()
        
        options = []
        placeholder = None
        
        if (self.config and 
            'Ticket' in self.config and 
            'Embed_menu' in self.config['Ticket'] and
            'dropdown' in self.config['Ticket']['Embed_menu'] and
            'opcoes' in self.config['Ticket']['Embed_menu']['dropdown']):
            
            for i, opcao in enumerate(self.config['Ticket']['Embed_menu']['dropdown']['opcoes']):
                options.append(discord.SelectOption(
                    label=opcao.get('label', f'Opção {i+1}'),
                    description=opcao.get('description', 'Sem descrição'),
                    emoji=opcao.get('emoji'),
                    value=opcao.get('value', f'opcao_{i+1}')
                ))
            
            placeholder = self.config['Ticket']['Embed_menu']['dropdown'].get('placeholder')
        
        else:
            options = [discord.SelectOption(
                label="⚠️ Configuração Inválida",
                description="Verifique o arquivo ticket.yml",
                emoji="⚠️",
                value="config_erro"
            )]
            placeholder = "❌ Erro na configuração"
        
        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=options,
            custom_id="ticket_dropdown"
        )
    
    def _load_config_from_file(self):
        if (self._config_cache and self._cache_time and 
            (datetime.datetime.now() - self._cache_time).seconds < 30):
            return self._config_cache
        
        try:
            with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                self._config_cache = yaml.safe_load(arquivo)
                self._cache_time = datetime.datetime.now()
                return self._config_cache
        except Exception:
            return None
    
    def _criar_permissoes_configuradas(self, guild, user):
        overwrites = {}
        
        if self.config and 'Ticket' in self.config and 'Ticket_permission' in self.config['Ticket']:
            everyone_perms = self.config['Ticket']['Ticket_permission'].get('everyone_permissions', {})
            if everyone_perms:
                overwrites[guild.default_role] = discord.PermissionOverwrite(**everyone_perms)
            else:
                overwrites[guild.default_role] = discord.PermissionOverwrite(read_messages=False, view_channel=False)
        else:
            overwrites[guild.default_role] = discord.PermissionOverwrite(read_messages=False, view_channel=False)
        
        if self.config and 'Ticket' in self.config and 'Ticket_permission' in self.config['Ticket']:
            user_perms = self.config['Ticket']['Ticket_permission'].get('users_permission', {})
            if user_perms:
                overwrites[user] = discord.PermissionOverwrite(**user_perms)
            else:
                overwrites[user] = discord.PermissionOverwrite(
                    read_messages=True, send_messages=True, view_channel=True,
                    attach_files=True, embed_links=True, read_message_history=True,
                    add_reactions=True
                )
            
            staff_roles = self.config['Ticket']['Ticket_permission'].get('cargo_staff', [])
            staff_permissions = self.config['Ticket']['Ticket_permission'].get('staff_permission', {})
            
            if staff_roles and staff_permissions:
                for role_id in staff_roles:
                    try:
                        role = guild.get_role(int(role_id))
                        if role:
                            overwrites[role] = discord.PermissionOverwrite(**staff_permissions)
                    except (ValueError, TypeError):
                        continue
        else:
            overwrites[user] = discord.PermissionOverwrite(
                read_messages=True, send_messages=True, view_channel=True,
                attach_files=True, embed_links=True, read_message_history=True,
                add_reactions=True
            )
        
        return overwrites
    
    def _get_option_label_by_value(self, value):
        if not self.config:
            return value
        
        dropdown_config = self.config.get('Ticket', {}).get('Embed_menu', {}).get('dropdown', {})
        opcoes = dropdown_config.get('opcoes', [])
        
        for opcao in opcoes:
            if opcao.get('value') == value:
                return opcao.get('label', value)
        
        return value
    
    async def _reset_dropdown_fast(self, original_message):
        try:
            await asyncio.sleep(0.1)
            new_view = TicketView(self.config)
            await original_message.edit(view=new_view)
        except Exception:
            pass
    
    async def _reset_dropdown_immediately(self, original_message):
        """Reseta o dropdown imediatamente após enviar o modal"""
        try:
            # Aguardar um tempo muito pequeno para garantir que o modal foi enviado
            await asyncio.sleep(0.05)
            new_view = TicketView(self.config)
            await original_message.edit(view=new_view)
        except Exception as e:
            print(f"❌ Erro ao resetar dropdown: {e}")
    
    async def _send_log_async(self, guild, user, ticket_channel, selected_option, ticket_id):
        try:
            if not self.config:
                return
            
            log_channel_id = self.config.get('log_channel_id')
            if not log_channel_id:
                return
            
            log_channel = guild.get_channel(log_channel_id)
            if not log_channel:
                return
            
            log_config = self.config.get('Ticket', {}).get('Embed_log_open', {})
            
            if log_config:
                log_title = log_config.get('title')
                log_description = log_config.get('description')
                log_color = log_config.get('color')
                
                if log_title and log_description and log_color:
                    if log_description:
                        category_name = self._get_option_label_by_value(selected_option)
                        
                        log_description = log_description.replace('{user}', str(user))
                        log_description = log_description.replace('{user_mention}', user.mention)
                        log_description = log_description.replace('{user_id}', str(user.id))
                        log_description = log_description.replace('{ticket_id}', str(ticket_id))
                        log_description = log_description.replace('{channel}', ticket_channel.mention)
                        log_description = log_description.replace('{guild}', guild.name)
                        log_description = log_description.replace('{category}', category_name)
                    
                    log_embed = discord.Embed(
                        title=log_title,
                        description=log_description,
                        color=int(log_color, 16) if isinstance(log_color, str) else log_color
                    )
                    
                    if log_config.get('thumbnail'):
                        log_embed.set_thumbnail(url=log_config['thumbnail'])
                    
                    if log_config.get('image'):
                        log_embed.set_image(url=log_config['image'])
                    
                    footer_text = log_config.get('footer_text')
                    footer_icon = log_config.get('footer_icon')
                    if footer_text:
                        log_embed.set_footer(text=footer_text, icon_url=footer_icon if footer_icon else None)
                    
                    if log_config.get('show_timestamp', True):
                        log_embed.timestamp = datetime.datetime.now()
                    
                    await log_channel.send(embed=log_embed)
            
        except Exception as e:
            print(f"❌ Erro ao enviar log: {e}")
    
    async def callback(self, interaction: discord.Interaction):
        try:
            if self.values[0] == "config_erro":
                await interaction.response.send_message(
                    "❌ Sistema de tickets mal configurado! Verifique o arquivo ticket.yml", 
                    ephemeral=True
                )
                return
            
            # Ao invés de criar o ticket imediatamente, abrir o modal
            selected_option = self.values[0]
            
            if not self.config:
                self.config = self._load_config_from_file()
            
            # Criar e mostrar o modal
            modal = TicketModal(selected_option, self.config, self)
            await interaction.response.send_modal(modal)
            
            # Resetar o dropdown imediatamente após enviar o modal
            asyncio.create_task(self._reset_dropdown_immediately(interaction.message))
            
        except Exception as e:
            print(f"❌ Erro no callback do dropdown: {e}")
            try:
                await interaction.response.send_message(
                    content=f"❌ Erro interno: {str(e)}", 
                    ephemeral=True
                )
            except:
                pass

class TicketModal(discord.ui.Modal):
    def __init__(self, selected_option, config, dropdown_instance):
        self.selected_option = selected_option
        self.config = config
        self.dropdown_instance = dropdown_instance
        
        # Obter o label da opção selecionada
        selected_label = self.dropdown_instance._get_option_label_by_value(selected_option)
        
        # Obter configurações do modal
        modal_config = self.config.get('Ticket', {}).get('Modal', {}) if self.config else {}
        
        # Título configurável
        modal_title = modal_config.get('title', '🎫 Criar Ticket - {category}')
        modal_title = modal_title.replace('{category}', selected_label)
        
        # Obter campos configurados ou usar padrão
        fields_config = modal_config.get('fields', self._get_default_fields())
        
        # Verificar se há pelo menos 1 campo
        if len(fields_config) < 1:
            fields_config = self._get_default_fields()
        
        # Criar campos dinamicamente (máximo 5 campos por limitação do Discord)
        input_fields = []
        for i, field in enumerate(fields_config[:5]):  # Discord permite máximo 5 campos
            try:
                style = discord.InputTextStyle.long if field.get('style') == 'long' else discord.InputTextStyle.short
                
                input_field = discord.ui.InputText(
                    label=field.get('label', f'Campo {i+1}'),
                    placeholder=field.get('placeholder', ''),
                    style=style,
                    required=field.get('required', True),
                    max_length=field.get('max_length', 1000),
                    min_length=field.get('min_length', 0)
                )
                input_fields.append(input_field)
            except Exception as e:
                print(f"❌ Erro ao criar campo {i}: {e}")
                # Usar campo padrão em caso de erro
                default_field = discord.ui.InputText(
                    label=f'Campo {i+1}',
                    placeholder='Digite aqui...',
                    style=discord.InputTextStyle.short,
                    required=True
                )
                input_fields.append(default_field)
        
        # Garantir que sempre temos pelo menos 1 campo
        if len(input_fields) < 1:
            input_fields.append(discord.ui.InputText(
                label='Descrição',
                placeholder='Digite aqui...',
                style=discord.InputTextStyle.long,
                required=True
            ))
        
        super().__init__(*input_fields, title=modal_title)
    
    def _get_default_fields(self):
        """Campos padrão caso não haja configuração"""
        return [
            {
                'label': '📧 Seu Email',
                'placeholder': 'Digite seu email para contato...',
                'style': 'short',
                'required': True,
                'max_length': 100,
                'min_length': 5
            },
            {
                'label': '📝 Descrição do Problema',
                'placeholder': 'Descreva detalhadamente seu problema ou dúvida...',
                'style': 'long',
                'required': True,
                'max_length': 1000,
                'min_length': 10
            }
        ]
    
    async def callback(self, interaction: discord.Interaction):
        try:
            # Verificar se há campos suficientes
            if len(self.children) < 1:
                await interaction.response.send_message(
                    "❌ Erro na configuração do modal! Nenhum campo encontrado.", 
                    ephemeral=True
                )
                return
            
            # Coletar todos os valores dos campos dinamicamente
            field_values = {}
            field_labels = []
            
            for i, child in enumerate(self.children):
                try:
                    value = child.value.strip() if child.value else ""
                    label = child.label
                    field_values[label] = value
                    field_labels.append(label)
                    
                    # Validar campos obrigatórios
                    if child.required and not value:
                        await interaction.response.send_message(
                            f"❌ Por favor, preencha o campo obrigatório: **{label}**!", 
                            ephemeral=True
                        )
                        return
                        
                except (AttributeError) as e:
                    await interaction.response.send_message(
                        f"❌ Erro ao acessar o campo {i+1}!", 
                        ephemeral=True
                    )
                    print(f"❌ Erro ao acessar campo {i}: {e}")
                    return
            
            # Validação especial para email (se houver campo com "email" no label)
            email_fields = [label for label in field_labels if 'email' in label.lower()]
            if email_fields:
                email_value = field_values[email_fields[0]]
                import re
                email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                if email_value and not re.match(email_pattern, email_value):
                    await interaction.response.send_message(
                        "❌ Por favor, insira um email válido!", 
                        ephemeral=True
                    )
                    return
            
            await interaction.response.defer(ephemeral=True)
            
            # Criar o ticket com as informações coletadas
            await self._criar_ticket_com_informacoes(interaction, field_values, field_labels)
            
        except Exception as e:
            print(f"❌ Erro no callback do modal: {e}")
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        f"❌ Erro interno: {str(e)}", 
                        ephemeral=True
                    )
                else:
                    await interaction.edit_original_response(
                        content=f"❌ Erro interno: {str(e)}"
                    )
            except Exception as edit_error:
                print(f"❌ Erro ao enviar mensagem de erro: {edit_error}")
    
    async def _criar_ticket_com_informacoes(self, interaction, field_values, field_labels):
        try:
            guild = interaction.guild
            user = interaction.user
            selected_option = self.selected_option
            
            selected_label = self.dropdown_instance._get_option_label_by_value(selected_option)
            
            category_id = self.config.get('ticket_category_id') if self.config else None
            if not category_id:
                await interaction.edit_original_response(
                    content="❌ Categoria não configurada!"
                )
                return
            
            category = guild.get_channel(category_id)
            if not category:
                await interaction.edit_original_response(
                    content="❌ Categoria não encontrada!"
                )
                return
            
            ticket_id = random.randint(1000, 9999)
            ticket_name = f"🎫┃ticket-{ticket_id}"
            
            overwrites = self.dropdown_instance._criar_permissoes_configuradas(guild, user)
            
            ticket_channel = await category.create_text_channel(
                name=ticket_name, 
                overwrites=overwrites
            )
            
            # Tópico com ID do dono para identificação posterior
            await ticket_channel.edit(topic=f"Ticket de Suporte - {selected_label} | Dono: {user.id}")
            
            # Criar embed inicial usando configurações
            initial_embed = None
            if self.config and 'Ticket' in self.config:
                embed_config = self.config['Ticket'].get('Embed_ticket_initial', {})
                
                if embed_config:
                    embed_title = embed_config.get('title')
                    embed_description = embed_config.get('description')
                    embed_color = embed_config.get('color')
                    
                    if embed_description:
                        embed_description = embed_description.replace('{user_mention}', user.mention)
                        embed_description = embed_description.replace('{category}', selected_label)
                        embed_description = embed_description.replace('{ticket_id}', str(ticket_id))
                        
                        # Substituir placeholders dinâmicos dos campos
                        for label, value in field_values.items():
                            # Criar placeholder baseado no label (removendo emojis e espaços)
                            placeholder_key = label.lower().replace('📧', '').replace('📝', '').replace('seu ', '').replace('do ', '').replace('da ', '').strip().replace(' ', '_')
                            embed_description = embed_description.replace(f'{{{placeholder_key}}}', value)
                            
                            # Manter compatibilidade com placeholders antigos
                            if 'email' in label.lower():
                                embed_description = embed_description.replace('{email}', value)
                            if 'descrição' in label.lower() or 'description' in label.lower():
                                embed_description = embed_description.replace('{description}', value)
                    
                    initial_embed = discord.Embed(
                        title=embed_title,
                        description=embed_description,
                        color=int(embed_color, 16) if isinstance(embed_color, str) else embed_color
                    )
                    
                    if embed_config.get('thumbnail'):
                        initial_embed.set_thumbnail(url=embed_config['thumbnail'])
                    
                    if embed_config.get('image'):
                        initial_embed.set_image(url=embed_config['image'])
                    
                    if embed_config.get('author_nome'):
                        initial_embed.set_author(
                            name=embed_config['author_nome'],
                            icon_url=embed_config.get('author_icone'),
                            url=embed_config.get('author_url')
                        )
                    
                    if embed_config.get('footer_text'):
                        initial_embed.set_footer(
                            text=embed_config['footer_text'],
                            icon_url=embed_config.get('footer_icon')
                        )
                    
                    if embed_config.get('show_timestamp', True):
                        initial_embed.timestamp = datetime.datetime.now()
            
            if not initial_embed:
                # Fallback se não houver configuração - criar descrição dinâmica
                description_parts = [
                    f"**👤 Solicitante:** {user.mention}",
                    f"**🏷️ Categoria:** {selected_label}",
                    f"**🆔 ID do Ticket:** `{ticket_id}`"
                ]
                
                # Adicionar todos os campos dinamicamente
                for label, value in field_values.items():
                    if value:  # Só adicionar se tiver valor
                        description_parts.append(f"**{label}:** {value}")
                
                initial_embed = discord.Embed(
                    title="🎫 Novo Ticket Criado",
                    description="\n".join(description_parts),
                    color=0x00FF7F,
                    timestamp=datetime.datetime.now()
                )
                
                initial_embed.set_footer(
                    text="Aguardando atendimento • Use os botões abaixo",
                    icon_url=guild.icon.url if guild.icon else None
                )
            
            # Usar a view inicial com botões configuráveis
            initial_view = InitialTicketView(self.config)
            
            await ticket_channel.send(
                content=f"{user.mention} 📋 **Seu ticket foi criado!**",
                embed=initial_embed, 
                view=initial_view
            )
            
            # Resetar dropdown e enviar log
            asyncio.create_task(self.dropdown_instance._reset_dropdown_fast(interaction.message))
            asyncio.create_task(self.dropdown_instance._send_log_async(guild, user, ticket_channel, selected_option, ticket_id))
            
            # Resposta vazia em vez da mensagem de sucesso
            await interaction.edit_original_response(content=" ")
            
        except Exception as e:
            print(f"❌ Erro ao criar ticket: {e}")
            try:
                await interaction.edit_original_response(
                    content=f"❌ Erro ao criar ticket: {str(e)}"
                )
            except:
                pass

class AddMemberModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(
            discord.ui.InputText(
                label="ID do Usuário",
                placeholder="Cole o ID do usuário aqui...",
                style=discord.InputTextStyle.short,
                required=True
            ),
            title="Adicionar Membro ao Ticket"
        )
    
    async def callback(self, interaction: discord.Interaction):
        user_id_value = self.children[0].value.strip()
        
        try:
            channel = interaction.channel
            guild = interaction.guild
            
            if not channel or not channel.name.startswith("🎫┃ticket-"):
                await interaction.response.send_message(
                    "❌ Este comando só funciona em canais de ticket!", 
                    ephemeral=True
                )
                return
            
            if not user_id_value.isdigit():
                await interaction.response.send_message(
                    "❌ ID inválido! Certifique-se de inserir apenas números.", 
                    ephemeral=True
                )
                return
            
            user_id = int(user_id_value)
            
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except discord.NotFound:
                    await interaction.response.send_message(
                        "❌ Usuário não encontrado! Verifique se o ID está correto e se o usuário está no servidor.", 
                        ephemeral=True
                    )
                    return
                except discord.HTTPException:
                    await interaction.response.send_message(
                        "❌ Erro ao buscar usuário. Tente novamente.", 
                        ephemeral=True
                    )
                    return
            
            member_overwrites = channel.overwrites_for(member)
            has_direct_overwrite = (member_overwrites.read_messages is not None or 
                                  member_overwrites.view_channel is not None)
            
            if has_direct_overwrite:
                await interaction.response.send_message(
                    f"⚠️ {member.mention} já foi adicionado a este ticket!", 
                    ephemeral=True
                )
                return
            
            try:
                with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                    config = yaml.safe_load(arquivo)
                
                user_perms = {}
                if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                    user_perms = config['Ticket']['Ticket_permission'].get('users_permission', {})
                
                if user_perms:
                    await channel.set_permissions(member, **user_perms)
                else:
                    await channel.set_permissions(
                        member, 
                        read_messages=True, 
                        send_messages=True,
                        view_channel=True,
                        attach_files=True,
                        embed_links=True
                    )
                
                embed = None
                if config and 'Ticket' in config:
                    embed_config = config['Ticket'].get('Embed_ticket_add_user', {})
                    
                    if embed_config:
                        embed_title = embed_config.get('title')
                        embed_description = embed_config.get('description')
                        embed_color = embed_config.get('color')
                        
                        if embed_description:
                            embed_description = embed_description.replace('{member.mention}', member.mention)
                            embed_description = embed_description.replace('{member}', str(member))
                            embed_description = embed_description.replace('{interaction.user.mention}', interaction.user.mention)
                            embed_description = embed_description.replace('{interaction.user}', str(interaction.user))
                            embed_description = embed_description.replace('{channel}', channel.mention)
                            embed_description = embed_description.replace('{guild}', guild.name)
                        
                        embed = discord.Embed(
                            title=embed_title,
                            description=embed_description,
                            color=int(embed_color, 16) if isinstance(embed_color, str) else embed_color
                        )
                        
                        if embed_config.get('thumbnail'):
                            embed.set_thumbnail(url=embed_config['thumbnail'])
                        
                        if embed_config.get('image'):
                            embed.set_image(url=embed_config['image'])
                        
                        footer_text = embed_config.get('footer_text')
                        footer_icon = embed_config.get('footer_icon')
                        if footer_text:
                            embed.set_footer(text=footer_text, icon_url=footer_icon if footer_icon else None)
                        
                        if embed_config.get('show_timestamp', True):
                            embed.timestamp = datetime.datetime.now()
                
                if embed:
                    await interaction.response.send_message(embed=embed)
                else:
                    await interaction.response.send_message("❌ Configuração de embed não encontrada!", ephemeral=True)
                
            except Exception:
                await channel.set_permissions(
                    member, 
                    read_messages=True, 
                    send_messages=True,
                    view_channel=True
                )
                
                await interaction.response.send_message("❌ Erro ao carregar configuração de embed!", ephemeral=True)
                return
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ Erro interno: {str(e)}", 
                ephemeral=True
            )

class RemoveMemberModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(
            discord.ui.InputText(
                label="ID do Usuário",
                placeholder="Cole o ID do usuário para remover...",
                style=discord.InputTextStyle.short,
                required=True
            ),
            title="Remover Membro do Ticket"
        )

    async def callback(self, interaction: discord.Interaction):
        user_id_value = self.children[0].value.strip()
        
        try:
            channel = interaction.channel
            guild = interaction.guild
            
            if not channel or not channel.name.startswith("🎫┃ticket-"):
                await interaction.response.send_message(
                    "❌ Este comando só funciona em canais de ticket!", 
                    ephemeral=True
                )
                return
            
            if not user_id_value.isdigit():
                await interaction.response.send_message(
                    "❌ ID inválido! Certifique-se de inserir apenas números.", 
                    ephemeral=True
                )
                return
            
            user_id = int(user_id_value)
            
            member = guild.get_member(user_id)
            if not member:
                try:
                    member = await guild.fetch_member(user_id)
                except discord.NotFound:
                    await interaction.response.send_message(
                        "❌ Usuário não encontrado! Verifique se o ID está correto e se o usuário está no servidor.", 
                        ephemeral=True
                    )
                    return
                except discord.HTTPException:
                    await interaction.response.send_message(
                        "❌ Erro ao buscar usuário. Tente novamente.", 
                        ephemeral=True
                    )
                    return
            
            ticket_owner_id = None
            if channel.topic and "Dono:" in channel.topic:
                try:
                    import re
                    match = re.search(r'Dono:\s*(\d+)', channel.topic)
                    if match:
                        ticket_owner_id = int(match.group(1))
                except (ValueError, AttributeError):
                    pass
            
            if ticket_owner_id and member.id == ticket_owner_id:
                await interaction.response.send_message(
                    "❌ Não é possível remover o dono do ticket! Use o botão 'Fechar Ticket' para encerrar.", 
                    ephemeral=True
                )
                return
            
            member_overwrites = channel.overwrites_for(member)
            
            has_direct_permissions = any([
                member_overwrites.view_channel is not None,
                member_overwrites.read_messages is not None,
                member_overwrites.send_messages is not None,
                member_overwrites.attach_files is not None
            ])
            
            if not has_direct_permissions:
                final_permissions = channel.permissions_for(member)
                
                if not final_permissions.view_channel:
                    await interaction.response.send_message(
                        f"🤔 **{member.mention}** não consegue ver este canal.\n\n"
                        f"**Status:** O usuário não está no ticket ou já foi removido.", 
                        ephemeral=True
                    )
                    return
                else:
                    await channel.set_permissions(
                        member, 
                        view_channel=False,
                        read_messages=False,
                        send_messages=False
                    )
            else:
                await channel.set_permissions(member, overwrite=None)
            
            embed = None
            try:
                with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                    config = yaml.safe_load(arquivo)
                
                if config and 'Ticket' in config:
                    embed_config = config['Ticket'].get('Embed_ticket_remove_user', {})
                    
                    if embed_config:
                        embed_title = embed_config.get('title')
                        embed_description = embed_config.get('description')
                        embed_color = embed_config.get('color')
                        
                        if embed_description:
                            embed_description = embed_description.replace('{member.mention}', member.mention)
                            embed_description = embed_description.replace('{member}', str(member))
                            embed_description = embed_description.replace('{interaction.user.mention}', interaction.user.mention)
                            embed_description = embed_description.replace('{interaction.user}', str(interaction.user))
                            embed_description = embed_description.replace('{channel}', channel.mention)
                            embed_description = embed_description.replace('{guild}', guild.name)
                        
                        embed = discord.Embed(
                            title=embed_title,
                            description=embed_description,
                            color=int(embed_color, 16) if isinstance(embed_color, str) else embed_color
                        )
                        
                        if embed_config.get('thumbnail'):
                            embed.set_thumbnail(url=embed_config['thumbnail'])
                        
                        if embed_config.get('image'):
                            embed.set_image(url=embed_config['image'])
                        
                        footer_text = embed_config.get('footer_text')
                        footer_icon = embed_config.get('footer_icon')
                        if footer_text:
                            embed.set_footer(text=footer_text, icon_url=footer_icon if footer_icon else None)
                        
                        if embed_config.get('show_timestamp', True):
                            embed.timestamp = datetime.datetime.now()
            
            except Exception:
                await interaction.response.send_message("❌ Erro ao carregar configuração de embed!", ephemeral=True)
                return
            
            if embed:
                await interaction.response.send_message(embed=embed)
            else:
                await interaction.response.send_message("❌ Configuração de embed não encontrada!", ephemeral=True)
            
        except Exception as e:
            await interaction.response.send_message(
                f"❌ Erro interno: {str(e)}", 
                ephemeral=True
            )

class AddMemberButton(discord.ui.Button):
    def __init__(self, config=None):
        label = "Add Member"
        emoji = "👥"
        style = discord.ButtonStyle.primary
        
        if config and 'Ticket' in config and 'Embed_ticket_channel' in config['Ticket']:
            button_config = config['Ticket']['Embed_ticket_channel'].get('buttons', {}).get('add_member', {})
            
            label = button_config.get('label', label)
            emoji = button_config.get('emoji', emoji)
            style_name = button_config.get('style', 'primary')
            style = getattr(discord.ButtonStyle, style_name, discord.ButtonStyle.primary)
        
        super().__init__(label=label, emoji=emoji, style=style, custom_id="add_member_button")
        self.config = config
    
    async def callback(self, interaction: discord.Interaction):
        if not interaction.channel or not interaction.channel.name.startswith("🎫┃ticket-"):
            await interaction.response.send_message(
                "❌ Este comando só funciona em canais de ticket!", 
                ephemeral=True
            )
            return
        
        has_permission = interaction.user.guild_permissions.manage_channels
        
        if not has_permission:
            try:
                with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                    config = yaml.safe_load(arquivo)
                
                if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                    staff_roles = config['Ticket']['Ticket_permission'].get('cargo_staff', [])
                    user_role_ids = [role.id for role in interaction.user.roles]
                    has_permission = any(int(staff_role_id) in user_role_ids for staff_role_id in staff_roles)
            except Exception:
                pass
        
        if not has_permission:
            await interaction.response.send_message(
                "❌ Você não tem permissão para adicionar membros ao ticket!", 
                ephemeral=True
            )
            return
        
        modal = AddMemberModal()
        await interaction.response.send_modal(modal)

class RemoveMemberButton(discord.ui.Button):
    def __init__(self, config=None):
        label = "Remove Member"
        emoji = "❌"
        style = discord.ButtonStyle.secondary
        
        if config and 'Ticket' in config and 'Embed_ticket_channel' in config['Ticket']:
            button_config = config['Ticket']['Embed_ticket_channel'].get('buttons', {}).get('remove_member', {})
            
            label = button_config.get('label', label)
            emoji = button_config.get('emoji', emoji)
            style_name = button_config.get('style', 'secondary')
            style = getattr(discord.ButtonStyle, style_name, discord.ButtonStyle.secondary)
        
        super().__init__(label=label, emoji=emoji, style=style, custom_id="remove_member_button")
        self.config = config
    
    async def callback(self, interaction: discord.Interaction):
        if not interaction.channel or not interaction.channel.name.startswith("🎫┃ticket-"):
            await interaction.response.send_message(
                "❌ Este comando só funciona em canais de ticket!", 
                ephemeral=True
            )
            return
        
        has_permission = interaction.user.guild_permissions.manage_channels
        
        if not has_permission:
            try:
                with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                    config = yaml.safe_load(arquivo)
                
                if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                    staff_roles = config['Ticket']['Ticket_permission'].get('cargo_staff', [])
                    user_role_ids = [role.id for role in interaction.user.roles]
                    has_permission = any(int(staff_role_id) in user_role_ids for staff_role_id in staff_roles)
            except Exception:
                pass
        
        if not has_permission:
            await interaction.response.send_message(
                "❌ Você não tem permissão para remover membros do ticket!", 
                ephemeral=True
            )
            return
        
        modal = RemoveMemberModal()
        await interaction.response.send_modal(modal)

class CloseTicketButton(discord.ui.Button):
    def __init__(self, config=None):
        self.config = config
        self.transcript = TicketTranscript()
        
        label = "Close Ticket"
        emoji = "🔒"
        style = discord.ButtonStyle.danger
        
        if config and 'Ticket' in config and 'Embed_ticket_initial' in config['Ticket']:
            button_config = config['Ticket']['Embed_ticket_initial'].get('buttons', {}).get('close_ticket', {})
            
            label = button_config.get('label', label)
            emoji = button_config.get('emoji', emoji)
            style_name = button_config.get('style', 'danger')
            style = getattr(discord.ButtonStyle, style_name, discord.ButtonStyle.danger)
        elif config and 'Ticket' in config and 'Embed_ticket_channel' in config['Ticket']:
            button_config = config['Ticket']['Embed_ticket_channel'].get('buttons', {}).get('close_ticket', {})
            
            label = button_config.get('label', label)
            emoji = button_config.get('emoji', emoji)
            style_name = button_config.get('style', 'danger')
            style = getattr(discord.ButtonStyle, style_name, discord.ButtonStyle.danger)
        
        super().__init__(label=label, emoji=emoji, style=style, custom_id="close_ticket_button")
    
    async def callback(self, interaction: discord.Interaction):
        try:
            channel = interaction.channel
            guild = interaction.guild
            user_who_closed = interaction.user
            
            if not channel or not channel.name.startswith("🎫┃ticket-"):
                await interaction.response.send_message(
                    "❌ Este não é um canal de ticket!", 
                    ephemeral=True
                )
                return
            
            ticket_owner_id = None
            if channel.topic and "Dono:" in channel.topic:
                try:
                    match = re.search(r'Dono:\s*(\d+)', channel.topic)
                    if match:
                        ticket_owner_id = int(match.group(1))
                except (ValueError, AttributeError):
                    pass
            
            is_ticket_owner = ticket_owner_id and user_who_closed.id == ticket_owner_id
            has_manage_permission = user_who_closed.guild_permissions.manage_channels
            
            is_staff = False
            if not has_manage_permission:
                try:
                    with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                        config = yaml.safe_load(arquivo)
                    
                    if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                        staff_roles = config['Ticket']['Ticket_permission'].get('cargo_staff', [])
                        user_role_ids = [role.id for role in user_who_closed.roles]
                        is_staff = any(int(staff_role_id) in user_role_ids for staff_role_id in staff_roles)
                except Exception:
                    pass
            else:
                is_staff = True
            
            if not is_ticket_owner and not is_staff:
                await interaction.response.send_message(
                    "❌ Apenas o dono do ticket ou membros da equipe podem fechar este ticket!", 
                    ephemeral=True
                )
                return
            
            await interaction.response.send_message("🔄 Gerando transcrição e fechando ticket...", ephemeral=True)
            
            # Criar transcript em memória
            transcript = TicketTranscript()
            html_content = await transcript.generate_transcript(channel)
            transcript_file = None
            if html_content:
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"ticket_{channel.name}_{timestamp}.html"
                transcript_bytes = io.BytesIO(html_content.encode('utf-8'))
                transcript_file = discord.File(transcript_bytes, filename=filename)
            
            original_message = None
            try:
                async for message in channel.history(limit=50, oldest_first=True):
                    if (message.author == guild.me and 
                        message.embeds and 
                        len(message.embeds) > 0 and
                        message.components):
                        original_message = message
                        break
            except Exception:
                pass
            
            ticket_owner = None
            if ticket_owner_id:
                ticket_owner = guild.get_member(ticket_owner_id)
                if ticket_owner:
                    try:
                        user_overwrite = channel.overwrites.get(ticket_owner)
                        if user_overwrite:
                            new_overwrite = discord.PermissionOverwrite.from_pair(*user_overwrite.pair())
                            new_overwrite.send_messages = False
                            await channel.set_permissions(ticket_owner, overwrite=new_overwrite)
                    except Exception:
                        pass
            
            close_embed = None
            if self.config and 'Ticket' in self.config:
                close_embed_config = self.config['Ticket'].get('Embed_ticket_closed', {})
                
                if close_embed_config:
                    embed_title = close_embed_config.get('title')
                    embed_description = close_embed_config.get('description')
                    embed_color = close_embed_config.get('color')
                    
                    if embed_description:
                        embed_description = embed_description.replace('{user}', str(ticket_owner) if ticket_owner else 'Usuário não identificado')
                        embed_description = embed_description.replace('{user_mention}', ticket_owner.mention if ticket_owner else 'Usuário não identificado')
                        embed_description = embed_description.replace('{closed_by}', str(user_who_closed))
                        embed_description = embed_description.replace('{closed_by_mention}', user_who_closed.mention)
                        embed_description = embed_description.replace('{channel}', channel.mention)
                        embed_description = embed_description.replace('{channel_name}', channel.name)
                        embed_description = embed_description.replace('{guild}', guild.name)
                        
                        ticket_id = "N/A"
                        try:
                            if 'ticket-' in channel.name:
                                ticket_id = channel.name.split('ticket-')[1]
                        except:
                            pass
                        embed_description = embed_description.replace('{ticket_id}', ticket_id)
                    
                    close_embed = discord.Embed(
                        title=embed_title,
                        description=embed_description,
                        color=int(embed_color, 16) if isinstance(embed_color, str) else embed_color
                    )
                    
                    if close_embed_config.get('thumbnail'):
                        close_embed.set_thumbnail(url=close_embed_config['thumbnail'])
                    
                    if close_embed_config.get('image'):
                        close_embed.set_image(url=close_embed_config['image'])
                    
                    footer_text = close_embed_config.get('footer_text')
                    footer_icon = close_embed_config.get('footer_icon')
                    if footer_text:
                        close_embed.set_footer(text=footer_text, icon_url=footer_icon if footer_icon else None)
                    
                    if close_embed_config.get('show_timestamp', True):
                        close_embed.timestamp = datetime.datetime.now()
            
            if original_message:
                try:
                    await original_message.edit(embed=close_embed, view=None)
                except Exception:
                    await channel.send(embed=close_embed)
            else:
                await channel.send(embed=close_embed)
            
            if self.config:
                log_channel_id = self.config.get('log_channel_id')
                if log_channel_id:
                    log_channel = guild.get_channel(log_channel_id)
                    if log_channel:
                        log_config = self.config.get('Ticket', {}).get('Embed_log_close', {})
                        
                        if log_config:
                            log_title = log_config.get('title')
                            log_description = log_config.get('description')
                            log_color = log_config.get('color')
                            
                            if log_title and log_description and log_color:
                                if log_description:
                                    log_description = log_description.replace('{closed_by}', str(user_who_closed))
                                    log_description = log_description.replace('{closed_by_mention}', user_who_closed.mention)
                                    log_description = log_description.replace('{channel_name}', channel.name)
                                    log_description = log_description.replace('{guild}', guild.name)
                                    
                                    if ticket_owner:
                                        log_description = log_description.replace('{ticket_owner}', str(ticket_owner))
                                        log_description = log_description.replace('{ticket_owner_mention}', ticket_owner.mention)
                                    else:
                                        log_description = log_description.replace('{ticket_owner}', 'Usuário não identificado')
                                        log_description = log_description.replace('{ticket_owner_mention}', 'Usuário não identificado')
                                
                                log_embed = discord.Embed(
                                    title=log_title,
                                    description=log_description,
                                    color=int(log_color, 16) if isinstance(log_color, str) else log_color,
                                    timestamp=datetime.datetime.now()
                                )
                                
                                if log_config.get('thumbnail'):
                                    log_embed.set_thumbnail(url=log_config['thumbnail'])
                                
                                if log_config.get('image'):
                                    log_embed.set_image(url=log_config['image'])
                                
                                footer_text = log_config.get('footer_text')
                                footer_icon = log_config.get('footer_icon')
                                if footer_text:
                                    log_embed.set_footer(text=footer_text, icon_url=footer_icon if footer_icon else None)
                                
                                # Enviar log com transcript anexado
                                if transcript_file:
                                    await log_channel.send(embed=log_embed, file=transcript_file)
                                else:
                                    await log_channel.send(embed=log_embed)
            
            await asyncio.sleep(5)
            await channel.delete(reason=f"Ticket fechado por {user_who_closed}")
            
        except Exception as e:
            try:
                await interaction.edit_original_response(content=f"❌ Erro interno: {str(e)}")
            except:
                pass

class InitialTicketView(discord.ui.View):
    def __init__(self, config=None):
        super().__init__(timeout=None)
        self.add_item(AssumeTicketButton(config))
        self.add_item(CloseTicketButton(config))

class AssumeTicketButton(discord.ui.Button):
    def __init__(self, config=None):
        self.config = config
        
        # Configurações padrão
        label = "Assumir Ticket"
        emoji = "👤"
        style = discord.ButtonStyle.success
        
        # Carregar configurações do arquivo
        if config and 'Ticket' in config and 'Embed_ticket_initial' in config['Ticket']:
            button_config = config['Ticket']['Embed_ticket_initial'].get('buttons', {}).get('assume_ticket', {})
            
            label = button_config.get('label', label)
            emoji = button_config.get('emoji', emoji)
            style_name = button_config.get('style', 'success')
            style = getattr(discord.ButtonStyle, style_name, discord.ButtonStyle.success)
        
        super().__init__(label=label, emoji=emoji, style=style, custom_id="assume_ticket_button")
    
    async def callback(self, interaction: discord.Interaction):
        try:
            channel = interaction.channel
            guild = interaction.guild
            staff_member = interaction.user
            
            if not channel or not channel.name.startswith("🎫┃ticket-"):
                await interaction.response.send_message(
                    "❌ Este não é um canal de ticket!", 
                    ephemeral=True
                )
                return
            
            # Verificar se é staff
            has_permission = staff_member.guild_permissions.manage_channels
            
            if not has_permission:
                try:
                    with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                        config = yaml.safe_load(arquivo)
                    
                    if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                        staff_roles = config['Ticket']['Ticket_permission'].get('cargo_staff', [])
                        user_role_ids = [role.id for role in staff_member.roles]
                        has_permission = any(int(staff_role_id) in user_role_ids for staff_role_id in staff_roles)
                except Exception:
                    pass
            
            if not has_permission:
                await interaction.response.send_message(
                    "❌ Apenas membros da equipe podem assumir tickets!", 
                    ephemeral=True
                )
                return
            
            # Obter informações do ticket
            ticket_owner_id = None
            ticket_id = "N/A"
            email = "Não informado"
            category = "Suporte"
            
            if channel.topic:
                try:
                    import re
                    # Extrair informações do tópico
                    match = re.search(r'Dono:\s*(\d+)', channel.topic)
                    if match:
                        ticket_owner_id = int(match.group(1))
                    
                    if 'ticket-' in channel.name:
                        ticket_id = channel.name.split('ticket-')[1]
                    
                    email_match = re.search(r'Email:\s*([^|]+)', channel.topic)
                    if email_match:
                        email = email_match.group(1).strip()
                    
                    category_match = re.search(r'Categoria:\s*([^|]+)', channel.topic)
                    if category_match:
                        category = category_match.group(1).strip()
                        
                except (ValueError, AttributeError):
                    pass
            
            ticket_owner = None
            if ticket_owner_id:
                ticket_owner = guild.get_member(ticket_owner_id)
            
            # Remover ou comentar estas linhas para não definir tópico com informações
            # if channel.topic:
            #     new_topic = channel.topic + f" | Staff: {staff_member.id}"
            #     await channel.edit(topic=new_topic)
            
            # Criar embed usando configurações
            embed = None

            if self.config and 'Ticket' in self.config:
                embed_config = self.config['Ticket'].get('Embed_ticket_channel', {})
                
                if embed_config:
                    embed_title = embed_config.get('title')
                    embed_description = embed_config.get('description')
                    embed_color = embed_config.get('color')
                    
                    if embed_description:
                        embed_description = embed_description.replace('{ticket_owner_mention}', ticket_owner.mention if ticket_owner else 'Usuário não encontrado')
                        embed_description = embed_description.replace('{ticket_id}', str(ticket_id))
                        embed_description = embed_description.replace('{email}', email)
                        embed_description = embed_description.replace('{category}', category)
                        embed_description = embed_description.replace('{staff_mention}', staff_member.mention)
                        embed_description = embed_description.replace('{staff_name}', staff_member.display_name)
                        embed_description = embed_description.replace('{timestamp}', datetime.datetime.now().strftime('%d/%m/%Y às %H:%M'))
                    
                    embed = discord.Embed(
                        title=embed_title,
                        description=embed_description,
                        color=int(embed_color, 16) if isinstance(embed_color, str) else embed_color
                    )
                    
                    if embed_config.get('thumbnail'):
                        embed.set_thumbnail(url=embed_config['thumbnail'])
                    
                    if embed_config.get('image'):
                        embed.set_image(url=embed_config['image'])
                    
                    if embed_config.get('author_nome'):
                        embed.set_author(
                            name=embed_config['author_nome'],
                            icon_url=embed_config.get('author_icone'),
                            url=embed_config.get('author_url')
                        )
                    
                    footer_text = embed_config.get('footer_text')
                    if footer_text:
                        footer_text = footer_text.replace('{staff_name}', staff_member.display_name)
                        embed.set_footer(
                            text=footer_text,
                            icon_url=staff_member.avatar.url if staff_member.avatar else embed_config.get('footer_icon')
                        )
                    
                    if embed_config.get('show_timestamp', True):
                        embed.timestamp = datetime.datetime.now()
            
            if not embed:
                # Fallback se não houver configuração
                embed = discord.Embed(
                    title="✅ Ticket Assumido",
                    description=f"**👤 Ticket assumido por:** {staff_member.mention}\n"
                               f"**🎫 ID do Ticket:** `{ticket_id}`\n"
                               f"**👥 Dono do Ticket:** {ticket_owner.mention if ticket_owner else 'Usuário não encontrado'}\n"
                               f"**📧 Email:** `{email}`",
                    color=0x00FF00,
                    timestamp=datetime.datetime.now()
                )
            
            # Editar a mensagem existente com o novo embed e a view principal
            view = CloseTicketView(self.config)
            await interaction.response.edit_message(embed=embed, view=view)
            
        except Exception as e:
            print(f"❌ Erro ao assumir ticket: {e}")
            try:
                await interaction.response.send_message(
                    f"❌ Erro interno: {str(e)}", 
                    ephemeral=True
                )
            except:
                pass

class AbandonTicketButton(discord.ui.Button):
    def __init__(self, config=None):
        self.config = config
        
        # Configurações padrão
        label = "Abandonar Ticket"
        emoji = "🚪"
        style = discord.ButtonStyle.secondary
        
        # Carregar configurações do arquivo
        if config and 'Ticket' in config and 'Embed_ticket_channel' in config['Ticket']:
            embed_config = config['Ticket']['Embed_ticket_channel']
            if 'buttons' in embed_config and 'abandon_ticket' in embed_config['buttons']:
                button_config = embed_config['buttons']['abandon_ticket']
                
                label = button_config.get('label', label)
                emoji = button_config.get('emoji', emoji)
                
                # Mapear estilo do string para ButtonStyle
                style_map = {
                    'primary': discord.ButtonStyle.primary,
                    'secondary': discord.ButtonStyle.secondary,
                    'success': discord.ButtonStyle.success,
                    'danger': discord.ButtonStyle.danger
                }
                style_str = button_config.get('style', 'secondary')
                style = style_map.get(style_str, discord.ButtonStyle.secondary)
        
        super().__init__(
            label=label,
            style=style,
            emoji=emoji,
            custom_id="abandon_ticket_button"
        )
    
    async def callback(self, interaction: discord.Interaction):
        try:
            channel = interaction.channel
            user = interaction.user
            
            # Verificar permissão usando a mesma lógica dos outros botões
            has_permission = user.guild_permissions.manage_channels
            
            if not has_permission:
                try:
                    with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                        config = yaml.safe_load(arquivo)
                    
                    if config and 'Ticket' in config and 'Ticket_permission' in config['Ticket']:
                        staff_roles = config['Ticket']['Ticket_permission'].get('cargo_staff', [])
                        user_role_ids = [role.id for role in user.roles]
                        has_permission = any(int(staff_role_id) in user_role_ids for staff_role_id in staff_roles)
                except Exception:
                    pass
            
            if not has_permission:
                await interaction.response.send_message(
                    "❌ Você não tem permissão para abandonar tickets.", 
                    ephemeral=True
                )
                return
            
            # Buscar a mensagem inicial do ticket
            initial_message = None
            async for message in channel.history(limit=50, oldest_first=True):
                if (message.author.bot and 
                    message.embeds and 
                    len(message.embeds) > 0 and 
                    message.components and 
                    len(message.components) > 0):
                    initial_message = message
                    break
            
            if not initial_message:
                await interaction.response.send_message(
                    "❌ Não foi possível encontrar a mensagem inicial do ticket.", 
                    ephemeral=True
                )
                return
            
            # Criar embed usando configuração
            if self.config and 'Ticket' in self.config and 'Embed_ticket_abandoned' in self.config['Ticket']:
                embed_config = self.config['Ticket']['Embed_ticket_abandoned']
                
                # Substituir placeholders na descrição
                description = embed_config.get('description', '').format(
                    user_mention=user.mention,
                    channel_mention=channel.mention
                )
                
                abandon_embed = discord.Embed(
                    title=embed_config.get('title', '🎫 Ticket Disponível'),
                    description=description,
                    color=int(embed_config.get('color', '0x00FF7F'), 16)
                )
                
                if embed_config.get('thumbnail'):
                    abandon_embed.set_thumbnail(url=embed_config['thumbnail'])
                
                if embed_config.get('image'):
                    abandon_embed.set_image(url=embed_config['image'])
                
                if embed_config.get('author_nome'):
                    abandon_embed.set_author(
                        name=embed_config['author_nome'],
                        icon_url=embed_config.get('author_icone'),
                        url=embed_config.get('author_url')
                    )
                
                if embed_config.get('footer_text'):
                    abandon_embed.set_footer(
                        text=embed_config['footer_text'],
                        icon_url=embed_config.get('footer_icon')
                    )
                
                if embed_config.get('show_timestamp', True):
                    abandon_embed.timestamp = datetime.datetime.now()
            else:
                # Fallback para embed padrão se não houver configuração
                abandon_embed = discord.Embed(
                    title="🎫 Ticket Disponível",
                    description=f"**👤 Ticket abandonado por:** {user.mention}\n"
                               f"**📍 Canal:** {channel.mention}\n\n"
                               "**Este ticket está novamente disponível para atendimento.**",
                    color=0x00FF7F,
                    timestamp=datetime.datetime.now()
                )
            
            # Criar view inicial
            initial_view = InitialTicketView(self.config)
            
            # Editar a mensagem inicial
            await initial_message.edit(
                embed=abandon_embed, 
                view=initial_view
            )
            
            # Responder à interação silenciosamente
            await interaction.response.defer()
            
        except Exception as e:
            print(f"❌ Erro no botão abandonar ticket: {e}")
            try:
                await interaction.response.send_message(
                    "❌ Erro interno. Tente novamente.", 
                    ephemeral=True
                )
            except:
                pass

class AbandonConfirmView(discord.ui.View):
    def __init__(self, config=None):
        super().__init__(timeout=None)
        self.config = config
    
    @discord.ui.button(label="Sim, Abandonar", style=discord.ButtonStyle.danger, emoji="✅")
    async def confirm_abandon(self, button: discord.ui.Button, interaction: discord.Interaction):
        try:
            channel = interaction.channel
            user = interaction.user
            
            # Criar transcript antes de fechar
            transcript = TicketTranscript()
            transcript_path = await transcript.save_transcript(channel)
            
            # Embed de abandono
            abandon_embed = discord.Embed(
                title="🚪 Ticket Abandonado",
                description=f"**👤 Abandonado por:** {user.mention}\n"
                           f"**📍 Canal:** `{channel.name}`\n"
                           f"**⏰ Data:** {datetime.datetime.now().strftime('%d/%m/%Y às %H:%M')}\n\n"
                           "**O canal será deletado em 3 segundos...**",
                color=0xFF6B35,
                timestamp=datetime.datetime.now()
            )
            
            await interaction.response.edit_message(
                embed=abandon_embed, 
                view=None
            )
            
            # Enviar log se configurado
            if self.config:
                log_channel_id = self.config.get('log_channel_id')
                if log_channel_id:
                    log_channel = interaction.guild.get_channel(log_channel_id)
                    if log_channel:
                        log_embed = discord.Embed(
                            title="🚪 Ticket Abandonado",
                            description=f"**👤 Abandonado por:** {user.mention}\n"
                                       f"**📍 Canal:** `{channel.name}`\n"
                                       f"**🌐 Servidor:** {interaction.guild.name}",
                            color=0xFF6B35,
                            timestamp=datetime.datetime.now()
                        )
                        
                        if transcript_path:
                            file = discord.File(transcript_path, filename=f"transcript_{channel.name}.html")
                            await log_channel.send(embed=log_embed, file=file)
                        else:
                            await log_channel.send(embed=log_embed)
            
            # Deletar canal após 3 segundos
            await asyncio.sleep(3)
            await channel.delete(reason=f"Ticket abandonado por {user}")
            
        except Exception as e:
            print(f"❌ Erro ao abandonar ticket: {e}")
    
    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary, emoji="❌")
    async def cancel_abandon(self, button: discord.ui.Button, interaction: discord.Interaction):
        embed = discord.Embed(
            title="✅ Cancelado",
            description="Abandono do ticket cancelado.",
            color=0x00FF7F
        )
        await interaction.response.edit_message(embed=embed, view=None)

class CloseTicketView(discord.ui.View):
    def __init__(self, config=None):
        super().__init__(timeout=None)
        self.add_item(AddMemberButton(config))
        self.add_item(RemoveMemberButton(config))
        self.add_item(AbandonTicketButton(config))  # Certifique-se de que esta linha existe
        self.add_item(CloseTicketButton(config))

class TicketView(discord.ui.View):
    def __init__(self, config=None):
        super().__init__(timeout=None)
        self.add_item(TicketDropdown(config))

class TicketTranscript:
    def __init__(self):
        self.template = self._load_template()
    
    def _load_template(self):
        try:
            with open('template.html', 'r', encoding='utf-8') as file:
                return file.read()
        except FileNotFoundError:
            raise FileNotFoundError("❌ Arquivo 'template.html' não encontrado! Certifique-se de que o arquivo está na pasta do bot.")
        except Exception as e:
            raise Exception(f"❌ Erro ao carregar template.html: {str(e)}")
    
    def _format_timestamp(self, timestamp):
        return timestamp.strftime("%d/%m/%Y às %H:%M")
    
    def _escape_html(self, text):
        return html.escape(text)
    
    def _get_user_role_color(self, member):
        if member.roles:
            highest_role = max([role for role in member.roles if role.name != "@everyone"], 
                             key=lambda r: r.position, default=None)
            if highest_role and highest_role.color.value != 0:
                return f"#{highest_role.color.value:06x}"
        return None
    
    def _get_user_avatar(self, user):
        if user.avatar:
            return user.avatar.url
        else:
            return user.default_avatar.url
    
    def _format_message_content(self, content):
        if not content:
            return ""
        
        content = self._escape_html(content)
        content = content.replace('\n', '<br>')
        content = re.sub(r'<@!?(\d+)>', r'<discord-mention type="user">\1</discord-mention>', content)
        content = re.sub(r'<#(\d+)>', r'<discord-mention type="channel">\1</discord-mention>', content)
        content = re.sub(r'`([^`]+)`', r'<discord-inline-code>\1</discord-inline-code>', content)
        content = re.sub(r'\*\*([^*]+)\*\*', r'<discord-bold>\1</discord-bold>', content)
        content = re.sub(r'\*([^*]+)\*', r'<discord-italic>\1</discord-italic>', content)
        
        return content
    
    def _format_embed(self, embed):
        if not embed:
            return ""
        
        embed_html = '<discord-embed slot="embeds"'
        
        if embed.color:
            embed_html += f' color="#{embed.color.value:06x}"'
        
        if embed.timestamp:
            embed_html += f' timestamp="{embed.timestamp.strftime("%m/%d/%Y")}"'
        
        embed_html += '>'
        
        if embed.title:
            embed_html += f'<discord-embed-title slot="title">{self._escape_html(embed.title)}</discord-embed-title>'
        
        if embed.description:
            description = self._format_message_content(embed.description)
            embed_html += f'<discord-embed-description class="embed" slot="description">{description}</discord-embed-description>'
        
        if embed.fields:
            embed_html += '<discord-embed-fields slot="fields">'
            for field in embed.fields:
                embed_html += f'<discord-embed-field field-title="{self._escape_html(field.name)}"'
                if field.inline:
                    embed_html += ' inline'
                embed_html += f'>{self._format_message_content(field.value)}</discord-embed-field>'
            embed_html += '</discord-embed-fields>'
        else:
            embed_html += '<discord-embed-fields slot="fields"></discord-embed-fields>'
        
        if embed.footer:
            embed_html += f'<discord-embed-footer slot="footer"'
            if embed.footer.icon_url:
                embed_html += f' footer-image="{embed.footer.icon_url}"'
            if embed.timestamp:
                embed_html += f' timestamp="{embed.timestamp.strftime("%m/%d/%Y")}"'
            embed_html += f'>{self._escape_html(embed.footer.text)}</discord-embed-footer>'
        
        if embed.thumbnail:
            embed_html += f'<discord-embed-thumbnail slot="thumbnail" url="{embed.thumbnail.url}"></discord-embed-thumbnail>'
        
        if embed.image:
            embed_html += f'<discord-embed-image slot="image" url="{embed.image.url}"></discord-embed-image>'
        
        embed_html += '</discord-embed>'
        return embed_html
    
    def _format_attachments(self, attachments):
        if not attachments:
            return ""
        
        attachments_html = ""
        for attachment in attachments:
            if attachment.content_type and attachment.content_type.startswith('image/'):
                attachments_html += f'<discord-attachment slot="attachments" url="{attachment.url}" alt="{self._escape_html(attachment.filename)}"></discord-attachment>'
            else:
                attachments_html += f'<a href="{attachment.url}" target="_blank">📎 {self._escape_html(attachment.filename)}</a><br>'
        
        return attachments_html
    
    def _format_message(self, message):
        attributes = f'author="{self._escape_html(message.author.display_name)}" ' \
                    f'avatar="{self._get_user_avatar(message.author)}"'
        
        role_color = self._get_user_role_color(message.author)
        if role_color:
            attributes += f' role-color="{role_color}"'
        
        if message.author.bot:
            attributes += ' bot="true"'
        
        if message.edited_at:
            attributes += ' edited'
        
        message_html = f'<discord-message {attributes}>'
        
        if message.content:
            message_html += self._format_message_content(message.content)
        
        for embed in message.embeds:
            message_html += self._format_embed(embed)
        
        message_html += self._format_attachments(message.attachments)
        message_html += '</discord-message>'
        return message_html
    
    async def generate_transcript(self, channel, ticket_info=None):
        try:
            messages = []
            async for message in channel.history(limit=None, oldest_first=True):
                messages.append(message)
            
            if not messages:
                return None
            
            guild = channel.guild
            guild_icon = guild.icon.url if guild.icon else ""
            
            header_html = f'''<discord-header channel="{self._escape_html(channel.name)}" icon="{guild_icon}" guild="{self._escape_html(guild.name)}"></discord-header>'''
            
            messages_html = ""
            for message in messages:
                try:
                    message_html = self._format_message(message)
                    messages_html += message_html
                except Exception:
                    continue
            
            content_html = f'''<discord-messages id="core">{messages_html}</discord-messages>'''
            script_html = '''<script>twemoji.parse(document.body);document.getElementById('core').style.maxHeight = window.innerHeight - 120 + "px";</script>'''
            
            html_content = self.template.replace('<body>', f'<body>\n\n{header_html}')
            html_content = html_content.replace('</body>', f'{content_html}</body>\n{script_html}')
            
            ticket_title = f"Ticket: {ticket_info.get('category', 'Suporte')} - {channel.name}" if ticket_info else f"Ticket - {channel.name}"
            html_content = html_content.replace('<title>MineVoxel | Ticket</title>', f'<title>{ticket_title}</title>')
            
            return html_content
            
        except Exception:
            return None

class TicketCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = self.carregar_config()
        self.guild_id = self.carregar_guild_id()
    
    def carregar_config(self):
        try:
            with open('Configs/ticket.yml', 'r', encoding='utf-8') as arquivo:
                config = yaml.safe_load(arquivo)
                return config
        except FileNotFoundError:
            return None
        except yaml.YAMLError:
            return None
        except Exception:
            return None
    
    def carregar_guild_id(self):
        try:
            with open('Configs/config.yml', 'r', encoding='utf-8') as arquivo:
                config = yaml.safe_load(arquivo)
                return config.get('guild_id')
        except Exception:
            return None
    
    @commands.Cog.listener()
    async def on_ready(self):
        if hasattr(self, '_views_registered'):
            return
        
        try:
            # Registrar as views persistentes
            self.bot.add_view(TicketView(self.config))
            self.bot.add_view(InitialTicketView(self.config))
            self.bot.add_view(CloseTicketView(self.config))
            
            self._views_registered = True
            # print("✅ Views do sistema de tickets registradas com sucesso!")
            
        except Exception as e:
            print(f"❌ Erro no on_ready do TicketCog: {e}")
    
    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot:
            return
        
        # Comando !transcript
        if message.content.lower() == '!transcript':
            try:
                # Verificar permissões
                if not message.author.guild_permissions.manage_channels:
                    await message.channel.send("❌ **Você não tem permissão para usar este comando!**")
                    return
                
                # Verificar se está no servidor correto
                if self.guild_id and message.guild.id != self.guild_id:
                    return
                
                # Deletar a mensagem do comando
                try:
                    await message.delete()
                except:
                    pass
                
                # Enviar mensagem de carregamento
                loading_msg = await message.channel.send("🔄 **Gerando transcript do canal...** Isso pode levar alguns segundos.")
                
                try:
                    # Criar instância do TicketTranscript
                    transcript_generator = TicketTranscript()
                    
                    # Gerar o transcript
                    html_content = await transcript_generator.generate_transcript(
                        channel=message.channel,
                        ticket_info={'category': 'Transcript Manual'}
                    )
                    
                    if not html_content:
                        await loading_msg.edit(content="❌ **Erro ao gerar transcript!** Não foi possível processar as mensagens do canal.")
                        return
                    
                    # Criar arquivo HTML
                    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"transcript_{message.channel.name}_{timestamp}.html"
                    
                    # Converter para bytes
                    html_bytes = html_content.encode('utf-8')
                    file_obj = io.BytesIO(html_bytes)
                    
                    # Criar o arquivo Discord
                    discord_file = discord.File(file_obj, filename=filename)
                    
                    # Criar embed de sucesso
                    embed = discord.Embed(
                        title="📋 Transcript Gerado",
                        description=f"✅ Transcript do canal **{message.channel.name}** foi gerado com sucesso!\n\n"
                                  f"📊 **Informações:**\n"
                                  f"• **Canal:** {message.channel.mention}\n"
                                  f"• **Solicitado por:** {message.author.mention}\n"
                                  f"• **Data:** {datetime.datetime.now().strftime('%d/%m/%Y às %H:%M')}\n"
                                  f"• **Arquivo:** `{filename}`",
                        color=0x00FF7F,
                        timestamp=datetime.datetime.now()
                    )
                    
                    embed.set_footer(
                        text="Sistema de Transcript • EcoStudios",
                        icon_url=message.guild.icon.url if message.guild.icon else None
                    )
                    
                    # Enviar o arquivo - CORRIGIDO
                    await loading_msg.delete()
                    await message.channel.send(
                        embed=embed,
                        file=discord_file
                    )
                    
                except Exception as e:
                    await loading_msg.edit(content=f"❌ **Erro ao gerar transcript:** {str(e)}")
                    print(f"❌ Erro no comando !transcript: {e}")
                    
            except Exception as e:
                await message.channel.send(f"❌ **Erro interno no comando !transcript:** {str(e)}")
                print(f"❌ Erro geral no comando !transcript: {e}")
                return
        
        if message.content.lower() == '!ticket':
            try:
                if not message.author.guild_permissions.manage_channels:
                    await message.channel.send("❌ **Você não tem permissão para usar este comando!**")
                    return
                
                if self.guild_id and message.guild.id != self.guild_id:
                    return
                
                if not self.config:
                    await message.channel.send("❌ **Sistema de tickets não configurado!**")
                    return
                
                try:
                    await message.delete()
                except:
                    pass
                
                if self.config and 'Ticket' in self.config and 'Embed_menu' in self.config['Ticket']:
                    embed_config = self.config['Ticket']['Embed_menu']
                    
                    embed = discord.Embed(
                        title=embed_config.get('title'),
                        description=embed_config.get('description'),
                        color=int(embed_config.get('color', '0x00FF7F'), 16)
                    )
                    
                    if embed_config.get('thumbnail'):
                        embed.set_thumbnail(url=embed_config['thumbnail'])
                    
                    if embed_config.get('image'):
                        embed.set_image(url=embed_config['image'])
                    
                    if embed_config.get('author_nome'):
                        embed.set_author(
                            name=embed_config['author_nome'],
                            icon_url=embed_config.get('author_icone'),
                            url=embed_config.get('author_url')
                        )
                    
                    if embed_config.get('footer_text'):
                        embed.set_footer(
                            text=embed_config['footer_text'],
                            icon_url=embed_config.get('footer_icon')
                        )
                    
                    if embed_config.get('show_timestamp', True):
                        embed.timestamp = datetime.datetime.now()
                
                view = TicketView(self.config)
                
                await message.channel.send(embed=embed, view=view)
                
            except Exception as e:
                await message.channel.send("❌ **Erro ao criar sistema de tickets!**")

def setup(bot):
    bot.add_cog(TicketCog(bot))